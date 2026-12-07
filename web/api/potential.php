<?php
// Sección 5 (PIB potencial): se calcula en Python bajo demanda (CLAUDE.md).
// POST con JSON: ver engine/potential/api.py para el formato de las peticiones.
declare(strict_types=1);
define('MV_BRIDGE', true);
require __DIR__ . '/_bridge.php';

$req = mv_read_request();
$route = $req['route'] ?? null;
if (!in_array($route, ['A', 'B', 'C', 'datasets'], true)) {
    mv_json_response(['ok' => false, 'error' => 'Vía desconocida (A, B, C o datasets)'], 400);
}
[$status, $res] = mv_run_python('potential', $req);
mv_json_response($res, $status);
