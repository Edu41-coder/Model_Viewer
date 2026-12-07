# Hoja de ruta — Model_Viewer

Cada etapa termina en un punto de control que se revisa con el usuario antes de continuar.
Estado: ☐ pendiente · ◐ en curso · ☑ hecha.

**Prioridad fijada por el usuario (dic. 2026):** el cálculo del PIB potencial es lo más importante. Por eso su motor (Python) se adelanta y va justo después del motor JavaScript. La interfaz del PIB potencial se integra en la interfaz base.

| # | Etapa | Contenido | Punto de control | Estado |
|---|---|---|---|---|
| 0 | Infraestructura | Carpetas, `.venv`, `.htaccess`, librerías JS locales (Plotly, KaTeX), `storage/` | pytest de humo en verde; Apache sirve la página vacía | ☑ |
| 1 | Calibraciones y especificación | `extract_calibration.py` → presets JSON; `symbols.json`; `docs/model_spec.md`, `docs/decisions.md` | Los JSON coinciden con las celdas del Excel | ☑ |
| 2 | Motor Python base | Economía cerrada; abierta en modo flexible y en modo fijo; avisos de restricciones | Tests "golden" de las Fig. 1–2, 4–6 y del modo fijo en verde | ☑ |
| 3 | Motor Python ampliado | Estado estacionario (V), Macronia, dinámica (A1–A6), curvas, barridos, multiplicadores, EML; fixtures para JS | Tests de identidades y de estado estacionario en verde | ☑ |
| 4 | Motor JavaScript | Réplica de las fórmulas en JS; `web/tests/parity.html` | Paridad 100 % con Python (verificada con Chrome sin ventana): 29 526 valores, 566 casos | ☑ |
| 5 | **Motor del PIB potencial** (prioridad) | Vía A (estructural), vía B (inversión del modelo: Phillips, Taylor, IS), vía C (HP, tendencia, Cobb-Douglas, Kalman), ruptura estructural; datos sintéticos de prueba; API PHP | Tests: recuperar el potencial conocido de series sintéticas (50 tests; vía B exacta, Kalman corr. 0,98) | ☑ |
| 6 | Datos de Bolivia | Descarga y documentación de series (BM, FMI, PWT 11.0, INE base 2017) en `data/bolivia/`, con fuente y fecha; pendiente: BCB mensual y INE por actividad hasta 2026T2 | Series cargadas y validadas; potencial de Bolivia calculado (11 tests; WDI = INE en 2017; gap 2025 entre −0,2 % y −3,5 %) | ☑ |
| 7 | Interfaz base | Multipantalla de 1–4 paneles, deslizadores, 4 escenarios, unidades, localStorage; IS/RR, Phillips, NX–q; **sección PIB potencial** | Primera demo usable: las 5 secciones se dibujan sin errores de consola en 1–4 paneles (capturas con Chrome sin ventana, `web/tests/ui_smoke.html` y `ui_probe.html`); vía C de Bolivia desde la interfaz; paridad y 174 tests en verde | ☑ |
| 8 | Catálogo completo | Todos los gráficos de las secciones 1–5 y panel de restricciones | Revisión gráfico a gráfico: `web/tests/ui_catalog.html` recorre 204 combinaciones (sección × gráfico × modo × 4 presets) sin errores; capturas de `ui_smoke.html?case=5..8` revisadas | ☑ |
| 9 | Explicaciones | Desplegables con KaTeX e intuición económica (en español); página "Notas sobre el paper" | 37 gráficos con explicación (`web/content/es/<sección>/<gráfico>.md`, respaldo en `comun/`); `ui_catalog.html` comprueba que todos existen y que ninguna fórmula falla en KaTeX; afirmaciones numéricas verificadas con el motor; `notas.html` | ☑ |
| 10 | Exportaciones | CSV/Excel, PNG/PDF, informe PDF | Ficheros correctos: `tests/test_export.py` (13 tests) y `web/tests/export_test.html` («EXPORT OK» en 7 casos con CSV, Excel, PDF de gráfico e informe vía PHP → Python) | ☑ |
| 11 | Macronia: cuenta de capital y balanza de pagos | Shock de cuenta de capital (W22, J125/J127), balanza de pagos, deuda externa y fiscal, métricas de valor en riesgo de la hoja ampliada (D-19) | Réplica de las celdas de la hoja con shocks no nulos (`tests/test_accounts.py`: transcripción literal celda a celda, valores del libro a 1e-12, 7 erratas de la hoja documentadas en D-30; paridad JS en 30 casos) | ☑ |
| 12 | Pulido | Rendimiento, manual de usuario, revisión final | Entrega: manual de usuario y manual de test (`web/ayuda.html`); `web/tests/perf.html` («RENDIMIENTO OK»: cálculo con mediana de 1,7 ms por panel, el dibujo depende de Plotly y la GPU); revisión final (pytest, paridad, catálogo, exportaciones, `.htaccess`, sin CDN) | ☑ |
