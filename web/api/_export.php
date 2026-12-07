<?php
// Exportaciones (etapa 10): común a export_xlsx.php y report_pdf.php.
// Python genera el fichero en memoria y lo devuelve en base64 dentro del JSON; aquí se envía como
// descarga binaria. No se escriben ficheros temporales en el servidor (D-29).
declare(strict_types=1);

if (!defined('MV_BRIDGE')) {
    http_response_code(404);
    exit;
}

const MV_EXPORT_MAX_BODY = 24 * 1024 * 1024;   // hasta 4 imágenes PNG a doble resolución

function mv_export(array $kinds): never
{
    $req = mv_read_request(MV_EXPORT_MAX_BODY);
    if (!in_array($req['kind'] ?? null, $kinds, true)) {
        mv_json_response(['ok' => false, 'error' => 'Tipo de exportación no admitido aquí'], 400);
    }
    [$status, $res] = mv_run_python('export', $req, 120);
    if ($status !== 200 || !is_string($res['data_b64'] ?? null)) {
        mv_json_response(['ok' => false, 'error' => $res['error'] ?? 'Error en la exportación'],
            $status === 200 ? 500 : $status);
    }
    $data = base64_decode($res['data_b64'], true);
    $mime = $res['mime'] ?? '';
    $name = (string)($res['filename'] ?? 'model_viewer');
    if ($data === false || !in_array($mime, ['application/pdf',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'], true)
        || !preg_match('/^[A-Za-z0-9_.-]{1,120}$/', $name)) {
        mv_json_response(['ok' => false, 'error' => 'Respuesta de exportación no válida'], 500);
    }
    http_response_code(200);
    header('Content-Type: ' . $mime);
    header('Content-Disposition: attachment; filename="' . $name . '"');
    header('Content-Length: ' . strlen($data));
    header('X-Content-Type-Options: nosniff');
    header('Cache-Control: no-store');
    echo $data;
    exit;
}
