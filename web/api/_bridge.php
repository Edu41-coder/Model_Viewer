<?php
// Puente PHP → motor Python (CLAUDE.md, "Arquitectura"): ejecuta
//   .venv/bin/python -I -m engine.cli <cmd>
// con proc_open en forma de array (sin shell: la entrada del usuario nunca llega a la línea
// de comandos), envía la petición JSON por stdin y devuelve el JSON de stdout.
declare(strict_types=1);

if (!defined('MV_BRIDGE')) {            // no se sirve directamente
    http_response_code(404);
    exit;
}

ini_set('serialize_precision', '-1');   // decimales más cortos que conservan el valor

const MV_ROOT = __DIR__ . '/../..';
const MV_MAX_BODY = 2 * 1024 * 1024;    // 2 MiB
const MV_ALLOWED_CMDS = ['solve', 'potential', 'export', 'countries'];

function mv_json_response(array $payload, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($payload, JSON_UNESCAPED_UNICODE);
    exit;
}

/** Lee el cuerpo JSON (las exportaciones admiten más: llevan las imágenes PNG de los gráficos) de la petición (POST) con límite de tamaño. */
function mv_read_request(int $maxBody = MV_MAX_BODY): array
{
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        mv_json_response(['ok' => false, 'error' => 'Usa POST con un cuerpo JSON'], 405);
    }
    $raw = file_get_contents('php://input', false, null, 0, $maxBody + 1);
    if ($raw === false || strlen($raw) > $maxBody) {
        mv_json_response(['ok' => false, 'error' => 'Petición demasiado grande'], 413);
    }
    try {
        $req = json_decode($raw, true, 64, JSON_THROW_ON_ERROR);
    } catch (JsonException) {
        mv_json_response(['ok' => false, 'error' => 'JSON no válido'], 400);
    }
    if (!is_array($req)) {
        mv_json_response(['ok' => false, 'error' => 'La petición debe ser un objeto JSON'], 400);
    }
    return $req;
}

/**
 * Variante para Windows (instalacion.md). Allí stream_select no funciona con las tuberías de
 * proc_open y Python necesita SYSTEMROOT: la salida va a dos ficheros temporales del sistema,
 * que se borran al terminar, y se espera al proceso con proc_get_status.
 */
function mv_run_python_windows(string $root, string $cmd, array $request, int $timeoutSec): array
{
    $python = $root . '\\.venv\\Scripts\\python.exe';
    if (!is_file($python)) {
        return [500, ['ok' => false, 'error' => 'No se encuentra el entorno Python (.venv\\Scripts\\python.exe)']];
    }
    $sysRoot = getenv('SYSTEMROOT') ?: 'C:\\Windows';
    $tmpDir = sys_get_temp_dir();
    $env = ['SYSTEMROOT' => $sysRoot, 'PATH' => $sysRoot . '\\System32;' . $sysRoot,
            'TEMP' => $tmpDir, 'TMP' => $tmpDir, 'PYTHONDONTWRITEBYTECODE' => '1', 'PYTHONUTF8' => '1',
            'OMP_NUM_THREADS' => '1', 'OPENBLAS_NUM_THREADS' => '1'];
    $outFile = tempnam($tmpDir, 'mvo');
    $errFile = tempnam($tmpDir, 'mve');
    $spec = [0 => ['pipe', 'r'], 1 => ['file', $outFile, 'w'], 2 => ['file', $errFile, 'w']];
    $proc = proc_open([$python, '-I', '-m', 'engine.cli', $cmd], $spec, $pipes, $root, $env);
    if (!is_resource($proc)) {
        @unlink($outFile); @unlink($errFile);
        return [500, ['ok' => false, 'error' => 'No se pudo iniciar Python']];
    }
    fwrite($pipes[0], json_encode($request, JSON_UNESCAPED_UNICODE));
    fclose($pipes[0]);
    $deadline = hrtime(true) / 1e9 + $timeoutSec;
    while (proc_get_status($proc)['running']) {
        if (hrtime(true) / 1e9 > $deadline) {
            proc_terminate($proc);
            proc_close($proc);
            @unlink($outFile); @unlink($errFile);
            return [504, ['ok' => false, 'error' => 'El cálculo superó el tiempo máximo']];
        }
        usleep(50000);
    }
    proc_close($proc);
    $out = (string)file_get_contents($outFile);
    $err = (string)file_get_contents($errFile);
    @unlink($outFile); @unlink($errFile);
    return mv_decode_python($out, $err, $cmd);
}

/** Ejecuta un comando de engine.cli y devuelve [código HTTP, respuesta decodificada]. */
function mv_run_python(string $cmd, array $request, int $timeoutSec = 90): array
{
    if (!in_array($cmd, MV_ALLOWED_CMDS, true)) {
        return [500, ['ok' => false, 'error' => 'Comando no permitido']];
    }
    $root = realpath(MV_ROOT);
    if (PHP_OS_FAMILY === 'Windows') {
        return mv_run_python_windows($root, $cmd, $request, $timeoutSec);
    }
    $python = $root . '/.venv/bin/python';
    if (!is_executable($python)) {
        return [500, ['ok' => false, 'error' => 'No se encuentra el entorno Python (.venv)']];
    }
    $env = ['PATH' => '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE' => '1', 'LANG' => 'C.UTF-8',
            'OMP_NUM_THREADS' => '1', 'OPENBLAS_NUM_THREADS' => '1'];
    $spec = [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']];
    $proc = proc_open([$python, '-I', '-m', 'engine.cli', $cmd], $spec, $pipes, $root, $env);
    if (!is_resource($proc)) {
        return [500, ['ok' => false, 'error' => 'No se pudo iniciar Python']];
    }
    fwrite($pipes[0], json_encode($request, JSON_UNESCAPED_UNICODE));
    fclose($pipes[0]);
    stream_set_blocking($pipes[1], false);
    stream_set_blocking($pipes[2], false);
    $out = $err = '';
    // reloj monotónico: un ajuste del reloj del sistema no debe agotar (ni alargar) el plazo
    $deadline = hrtime(true) / 1e9 + $timeoutSec;
    while (true) {
        $read = [$pipes[1], $pipes[2]];
        $w = $e = null;
        $left = $deadline - hrtime(true) / 1e9;
        if ($left <= 0) {
            proc_terminate($proc, 9);
            proc_close($proc);
            return [504, ['ok' => false, 'error' => 'El cálculo superó el tiempo máximo']];
        }
        if (stream_select($read, $w, $e, (int)ceil($left)) === false) {
            break;
        }
        foreach ($read as $r) {
            $chunk = fread($r, 65536);
            if ($r === $pipes[1]) { $out .= (string)$chunk; } else { $err .= (string)$chunk; }
        }
        if (feof($pipes[1]) && feof($pipes[2])) {
            break;
        }
    }
    fclose($pipes[1]);
    fclose($pipes[2]);
    proc_close($proc);
    return mv_decode_python($out, $err, $cmd);
}

/** Decodifica la respuesta JSON de engine.cli. */
function mv_decode_python(string $out, string $err, string $cmd): array
{
    try {
        $res = json_decode($out, true, 512, JSON_THROW_ON_ERROR);
    } catch (JsonException) {
        // no se reenvía stderr al navegador (podría contener rutas): queda en el log de Apache
        error_log('Model_Viewer: respuesta no JSON de engine.cli ' . $cmd . ': ' . substr($err, 0, 2000));
        return [500, ['ok' => false, 'error' => 'El motor Python no devolvió una respuesta válida']];
    }
    return [($res['ok'] ?? false) ? 200 : 422, $res];
}
