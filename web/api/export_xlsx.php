<?php
// Exportación a Excel (openpyxl): datos de uno o varios gráficos, parámetros, escenarios y
// resultados recalculados con el motor Python. Formato de la petición: engine/export/api.py.
declare(strict_types=1);
define('MV_BRIDGE', true);
require __DIR__ . '/_bridge.php';
require __DIR__ . '/_export.php';

mv_export(['xlsx']);
