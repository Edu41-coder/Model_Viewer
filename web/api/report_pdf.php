<?php
// PDF de un gráfico (kind = chart_pdf) o informe completo (kind = report), con reportlab.
// Formato de la petición: engine/export/api.py.
declare(strict_types=1);
define('MV_BRIDGE', true);
require __DIR__ . '/_bridge.php';
require __DIR__ . '/_export.php';

mv_export(['chart_pdf', 'report']);
