<?php
// Model_Viewer — interfaz principal (etapa 7).
// Los presets (engine/calibrations/*.json y los de los países, D-31) y el diccionario de símbolos se incrustan en la
// página: engine/ no es accesible por la web (.htaccess) y así no hace falta otra petición.
declare(strict_types=1);
ini_set('serialize_precision', '-1');

$cal = realpath(__DIR__ . '/../engine/calibrations');
$presets = [];
foreach (glob($cal . '/*.json') ?: [] as $file) {
    $id = basename($file, '.json');
    if ($id === 'symbols' || !preg_match('/^[a-z][a-z0-9_]{0,63}$/', $id)) {
        continue;
    }
    $data = json_decode((string)file_get_contents($file), true);
    if (is_array($data)) {
        $presets[$id] = $data;
    }
}
// D-31: presets de los países guardados (storage/countries/<ISO3>/calibration.json). Solo
// carpetas con código ISO3 y presets cuyo id no choque con uno fijo.
$countries = realpath(__DIR__ . '/../storage/countries');
if ($countries !== false) {
    foreach (glob($countries . '/*/calibration.json') ?: [] as $file) {
        $iso3 = basename(dirname($file));
        if (!preg_match('/^[A-Z]{3}$/', $iso3) || is_link(dirname($file)) || is_link($file)) {
            continue;
        }
        $data = json_decode((string)file_get_contents($file), true);
        $id = is_array($data) ? (string)($data['id'] ?? '') : '';
        if ($id === '' || !preg_match('/^[a-z][a-z0-9_]{0,63}$/', $id) || isset($presets[$id])) {
            continue;
        }
        $presets[$id] = $data;
    }
}
$symbols = json_decode((string)file_get_contents($cal . '/symbols.json'), true);
$boot = ['presets' => $presets, 'symbols' => $symbols];
$json = json_encode($boot, JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP);
?><!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Model_Viewer — Galaxia algebraica de modelos macroeconómicos (Tanner, 2017)</title>
  <link rel="stylesheet" href="vendor/katex/katex.min.css">
  <link rel="stylesheet" href="assets/css/app.css">
</head>
<body>
  <div id="app">
    <header id="topbar"></header>
    <div id="main">
      <aside id="sidebar" aria-label="Parámetros y escenarios"></aside>
      <main id="panels" class="l1"></main>
    </div>
  </div>
  <script type="application/json" id="mv-boot"><?= $json ?></script>
  <script src="vendor/katex/katex.min.js"></script>
  <script src="vendor/plotly.min.js"></script>
  <script type="module" src="assets/js/ui/main.js"></script>
</body>
</html>
