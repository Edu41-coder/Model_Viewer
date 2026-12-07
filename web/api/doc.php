<?php
// Ayuda: sirve, en solo lectura, los registros técnicos de docs/ (carpeta protegida por .htaccess),
// para leerlos en web/ayuda.html sin duplicar los ficheros. Lista blanca cerrada: el nombre pedido
// nunca se usa para construir una ruta.
declare(strict_types=1);

const MV_DOCS = [
    'decisiones' => 'decisions.md',
    'desarrollo' => 'errores_y_correcciones.md',
];

$name = $_GET['name'] ?? '';
if (!is_string($name) || !array_key_exists($name, MV_DOCS)) {
    http_response_code(404);
    header('Content-Type: text/plain; charset=utf-8');
    echo 'Documento desconocido';
    exit;
}
$path = dirname(__DIR__, 2) . '/docs/' . MV_DOCS[$name];
$text = @file_get_contents($path);
if ($text === false) {
    http_response_code(500);
    header('Content-Type: text/plain; charset=utf-8');
    echo 'No se pudo leer el documento';
    exit;
}
header('Content-Type: text/markdown; charset=utf-8');
header('Cache-Control: no-cache');
header('X-Content-Type-Options: nosniff');
echo $text;
