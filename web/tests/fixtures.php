<?php
// Sirve tests/fixtures/golden_<name>.json para la página de paridad (tests/ está
// protegido por .htaccess). Solo nombres de una lista blanca: nunca rutas del usuario.
declare(strict_types=1);

const ALLOWED = ['closed', 'flexible', 'fixed', 'expanded', 'analysis', 'dynamic', 'steady_state', 'accounts'];

$name = $_GET['name'] ?? '';
// D-31 (web/tests/countries_test.html): la serie anual de la copia congelada de Bolivia, sin su
// cabecera, como un CSV que subiría un usuario
if ($name === 'bol_anual') {
    $lines = file(dirname(__DIR__, 2) . '/tests/fixtures/countries/BOL/anual.csv', FILE_IGNORE_NEW_LINES);
    header('Content-Type: text/csv; charset=utf-8');
    header('Cache-Control: no-store');
    echo implode("\n", array_filter($lines, fn($l) => !str_starts_with($l, '#'))) . "\n";
    exit;
}
if (!is_string($name) || !in_array($name, ALLOWED, true)) {
    http_response_code(404);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error' => 'Fixture desconocido', 'allowed' => ALLOWED]);
    exit;
}
$path = dirname(__DIR__, 2) . '/tests/fixtures/golden_' . $name . '.json';
if (!is_file($path)) {
    http_response_code(404);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error' => 'Fixture no generado: ejecuta .venv/bin/python -m engine.cli fixtures']);
    exit;
}
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
readfile($path);
