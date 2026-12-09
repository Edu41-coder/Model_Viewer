<?php
// Paquetes de país (D-31, etapa 13.5): listar, descargar por ISO3, subir CSV o un paquete zip,
// validar, guardar (con calibración opcional), descartar, borrar, exportar y recalibrar.
// POST con JSON; formato en engine/countries/api.py. Solo Python escribe en storage/.
// La acción "export" devuelve el zip como descarga binaria (como _export.php); el resto, JSON.
declare(strict_types=1);
define('MV_BRIDGE', true);
require __DIR__ . '/_bridge.php';

const MV_COUNTRIES_MAX_BODY = 12 * 1024 * 1024;   // hasta 4 CSV de 2 MiB o un zip de 8 MiB
const MV_COUNTRIES_TIMEOUT = [
    'download' => 180,   // la primera descarga baja también la Penn World Table (≈ 35 s)
    'save' => 150, 'validate' => 150, 'calibrate' => 150,   // calibración: Kalman (≈ 10 s)
    'rate_options' => 150,   // D-32: sin calibración guardada, calibra sin escribir
    'upload' => 60, 'upload_package' => 60, 'update' => 60,
    'list' => 30, 'get' => 30, 'template' => 30, 'discard' => 30, 'delete' => 30,
    'export' => 30, 'remove_calibration' => 30, 'cache' => 30,
    'import_inspect' => 60, 'import_preview' => 60, 'import_apply' => 90,   // D-35
];

$req = mv_read_request(MV_COUNTRIES_MAX_BODY);
$action = $req['action'] ?? null;
if (!is_string($action) || !array_key_exists($action, MV_COUNTRIES_TIMEOUT)) {
    mv_json_response(['ok' => false, 'error' => 'Acción desconocida'], 400);
}
[$status, $res] = mv_run_python('countries', $req, MV_COUNTRIES_TIMEOUT[$action]);

if ($action === 'export' && $status === 200) {
    $zip = base64_decode((string)($res['result']['zip_b64'] ?? ''), true);
    $name = (string)($res['result']['filename'] ?? '');
    if ($zip === false || !preg_match('/^pais_[A-Z]{3}_\d{4}-\d{2}-\d{2}\.zip$/', $name)) {
        mv_json_response(['ok' => false, 'error' => 'Error al exportar'], 500);
    }
    header('Content-Type: application/zip');
    header('Content-Disposition: attachment; filename="' . $name . '"');
    header('Content-Length: ' . strlen($zip));
    header('Cache-Control: no-store');
    echo $zip;
    exit;
}
mv_json_response($res, $status);
