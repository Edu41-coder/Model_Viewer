# CLAUDE.md — Model_Viewer

Aplicación web local para visualizar y manipular interactivamente los modelos de
**Tanner (2017), "The Algebraic Galaxy of Simple Macroeconomic Models: A Hitchhiker's Guide"**,
IMF WP/17/123 (`ssrn-3014034.pdf`, en la raíz). El usuario modifica parámetros y shocks con
deslizadores y ve al instante todos los gráficos derivados de las ecuaciones.

- Idioma de la interfaz, textos, explicaciones y mensajes: **español**. Código e identificadores: inglés.
- Uso local en XAMPP: `http://localhost/Model_Viewer/`. Un solo usuario, sin login.
- **No usar git** en este proyecto (decisión del usuario).

## Fuentes de verdad

| Fuente | Uso |
|---|---|
| `ssrn-3014034.pdf` | Ecuaciones. Citar siempre el nº de ecuación del paper en código y explicaciones. |
| `data/Tanner HHG CLOSED ECON VERSION FOR RELEASE FEB2017.xlsx` | Calibración **exacta** de la economía cerrada (Fig. 1–2). `MAY2015` es casi idéntico. |
| `data/Tanner Small Model Fixed Exchange Rate.xlsx` | Calibración de largo plazo de la economía abierta de las Fig. 4–6 (Y^P = 18.334). Es una variante con tipo de cambio fijo: **no** contiene la regla de Taylor. |
| `data/TANNER EXPANDED SIMPLE MODEL FOR WEB MAY2017.xlsx` | Modelo ampliado (hoja `OPTIONAL FULL MODEL APPENDIX`): acelerador, spread de crédito, consumo sensible al tipo de interés, balanza de pagos. Base del preset "Macronia". |

Los ficheros de `data/` son **solo lectura** (hojas Excel y datos de ejemplo). Excepción (D-31, etapa 13): los datos de cada país pasan a ser paquetes en `storage/countries/<ISO3>/`, que el usuario puede importar, guardar y **borrar de verdad**, Bolivia incluida. La extracción reproducible se hace con
`engine/tools/extract_calibration.py`, que genera los `engine/calibrations/*.json`.

## Las 5 secciones (conmutables, o 1–4 paneles simultáneos en multipantalla)

1. **Economía abierta** (Parte IV, ec. 15–35). Es la sección principal.
2. **Economía cerrada** (Partes II–III, ec. 1–14). Sirve de referencia y para comparar con la abierta.
3. **Estado estacionario** (Parte V, ec. 36–52). Ratios de largo plazo a partir de parámetros profundos (A_N, A_X, P_X, α, δ, τ, r̄, L).
4. **Dinámica / Macronia** (Apéndice, ec. A1–A6). Incluye acelerador (φ_Icyc), suavizado de tasas (ρ, con i_{t−1}) y simulación de T periodos.

5. **PIB potencial** (país de referencia: **Bolivia**; desde la etapa 13, cualquier país importado, D-31). El usuario elige la vía con un selector:
   - **A. Estructural:** Y^P = Y^SS a partir de parámetros profundos (ec. 40 y 46). Sin datos.
   - **B. Inversión del modelo para un año:** a partir de los datos observados (Y, π, πᵉ, i, efp, ln TT, ss) se deduce el gap por tres vías: Phillips (26), Taylor (25) e IS (24). Y^P = Y / (1 + gap). Se muestran las tres estimaciones y su dispersión, que sirve como diagnóstico de la calibración.
   - **C. Estadística con series históricas:** filtro HP (λ elegible), tendencia lineal o log-lineal, función de producción Cobb-Douglas (K, L, PTF tendencial) y filtro de Kalman con curva de Phillips (opcional, el último en implementarse). Gráfico comparativo de métodos.

   Cada vía tiene un botón **"Usar este Y^P en los modelos"**, que actualiza Y^P en las secciones 1–4 (los niveles cambian; los resultados en % no).
   Esta sección se calcula en Python, bajo demanda, a través de `web/api/potential.php`; no se recalcula con cada movimiento de deslizador.
   Datos: paquete de país `storage/countries/BOL/` (D-31; antes `data/bolivia/`; CSV con fuente y fecha de descarga en la cabecera): `anual.csv` (WDI, base 2017, 1960–2025; inicio sugerido 1990), `anual_con_proyecciones.csv` (+2026–2031 del WEO, marcadas) y `trimestral.csv` (INE base 2017, 2017T1–2025T2, retropolado a 1990T1 con el cuadro 01.01.01 del INE en base 1990, empalmado en 2017 como el WDI (D-36); desestacionalizado con STL). Se generan con `engine/tools/fetch_bolivia.py` (D-24). El conjunto **sintético** (`data/samples/synthetic_bolivia_like*.csv`) sigue disponible para probar los métodos y se etiqueta como tal. Nunca se presentan datos sintéticos como reales.
   Fuentes: Banco Mundial WDI, FMI WEO (oct. 2026), Penn World Table 11.0 e INE Bolivia. El INE ya publica las cuentas con **año de referencia 2017**, no a precios de 1990. Pendientes: los cuadros por actividad del INE hasta 2026T2 y las series mensuales del BCB y del IPC.

### Régimen cambiario (sección 1) y Bolivia

- La sección 1 tiene un selector de **modo: "flexible" (por defecto) / "fijo"**.
  - El modo **flexible** son las ec. 24–30 del paper.
  - El modo **fijo** replica la hoja `Main Dashboard` de `Tanner Small Model Fixed Exchange Rate.xlsx`: la tasa sigue a la externa, la política monetaria es exógena y el ajuste se hace por inflación. Esa hoja aporta además sus propios golden tests.
  - Ambos modos comparten gráficos y escenarios, para poder comparar regímenes.
- **Bolivia hoy (según el usuario, dic. 2026):** tipo de cambio **flexible**, que fluctúa aproximadamente entre 12 y 13 Bs/USD. Se modela con el modo flexible, **no** como fijo a la media.
  - La intervención del BCB (flotación administrada) se representa con el coeficiente de efp en la regla de Taylor (25), que es un deslizador. Vale 1 en el paper; un valor más alto significa más defensa de la moneda.
  - El nivel nominal no entra en las ecuaciones (todo está en desviaciones; q es un índice con base 100). Se usa `S_nominal` = 12.5 Bs/USD (editable) solo para convertir niveles de Bs a USD en tablas y exportaciones.
- **Periodo nov. 2011 – jun. 2026:** tipo de cambio fijo (6,96 Bs/USD). Para analizar ese periodo se usa el modo fijo. El régimen flexible empezó el **29-jun-2026** (RM 245/2026; primer tipo oficial: 9,73 Bs/USD).
  - En la vía C de la sección 5, el cambio de régimen se marca como **ruptura estructural** y se avisa de que los filtros pueden sesgarse cerca de esa fecha.
  - Rupturas en los datos: `2011Q4, 2026Q3` (trimestral) y `2012, 2026` (anual) (D-14).

## Decisiones de modelización (documentar también en `docs/decisions.md`)

- **Se sigue el cuerpo principal del paper** (ec. 24, 27, 29, 30) cuando hay discrepancias.
- **(A3)** escribe `(φ_Ir + η_nx)`; se usa `(φ_Ir − η_nx)` como en (24). Lo confirma la hoja ampliada (celda `J101 = φ_C + φ_Ir − η_nx`).
- **Denominador de la IS (24), (28) y (29):** se usa `k = 1 − (1−σ_cyc)(1−τ) + im_cyc`. El paper imprime `− im_cyc` (D-15).
- **Condición EML (35):** el signo impreso está invertido respecto a (34). Se implementa "una relajación mejora la balanza" ⇔ `η_nx·(b_RRgap/den + 1) + im_cyc/den > 0` (D-10).
- **Modo fijo:** las fórmulas de shock de oferta e inflación externa de la hoja violan la identidad Y = C+I+G+NX. Se usa la forma derivada (D-06).
- **Lista completa de decisiones:** `docs/decisions.md` (D-01 a D-36). Citar el identificador D-xx en el código.
- **Errores propios del desarrollo** (código, cálculo, supuestos): registro en `docs/errores_y_correcciones.md`. Cada nuevo error detectado se añade allí con su corrección.
- **Versión para el usuario final:** `web/content/es/erratas.md`, que se muestra en la interfaz como "Notas sobre el paper". Toda nueva errata o incoherencia se añade **a los dos ficheros**.
- **Lista exhaustiva de errores:** `web/content/es/lista_errores.md` (`web/ayuda.html?doc=errores`) reúne paper, hojas Excel, datos, errores del desarrollo e imprecisiones. Todo error nuevo se añade también allí.
- **Convención de signos externa:** η_im < 0 (texto, p. 17) y (18') se aplican tal cual:
  `IM = Y^P[im + im_cyc·gap − η_im(r − r̄) + η_im·efp − η_im·ν·ln TT]`. Por tanto η_nx = η_x − η_im > 0 y la condición de Marshall-Lerner estrecha es (η_x − η_im) > 0. Las hojas Excel usan exactamente esta convención.
- **Tipo de cambio real:** q = efp + r̄ − r + q̄, con q̄ = 0. Si sube, el tipo de cambio se deprecia. Índice = 100·(1 + q).
- **Términos de intercambio:** ln TT = (desv. log precio de exportación) − (desv. log precio de importación).
- **Restricciones** (den < 0, φ_Ir − η_nx < 0, coherencia de la ec. 31 y su nota 6, EML de la ec. 35, rangos 0 < σ_cyc < 1, etc.): **se avisa sin bloquear**. Se muestra un distintivo de advertencia y una explicación, y el cálculo continúa.
- **Etiqueta engañosa en las hojas:** la celda "Sigma" (`C5`) actúa como α en las fórmulas de estado estacionario. Ambos valen 0.3.

## Calibraciones (presets; el usuario puede editar cualquier valor)

**`paper_closed`** (exacta, Fig. 1–2): A = 0.15, ρ_time = 0.02, τ = 0.15, L = 145, δ = 0.05, α = 0.3 → K^SS = 61.153, Y^P = 16.787;
1 − σ_cyc = 0.3, φ_Ir = −0.6, β_π = 1.5, β_gap = 0.5, η = 0.7, π* = 3 %, r̄ = 2 %.

**`paper_open`** (Fig. 4–6):
- **Largo plazo (exacto, del libro "Fixed Exchange Rate"):** A_N = A_X = 0.15 y L_N = L/1.03 en la hoja; los presets usan la calibración coherente con igualación salarial (D-17): A_N = 0.15565, A_X = 0.07453, L_N = 0.921·L. Además P_X = 1, α = 0.3, τ = γ = 0.15, L = 145, δ = 0.05, r^EXT = 0.5 %, rp = 1.5 % (r̄ = 2 %), (1 − σ̃) = 0.65, ψ = 0.182143, x = 0.079104, im = 0.061246, nx = 0.017857, Y^P = 18.33428.
- **Corto plazo (RECONSTRUIDO por ajuste a la Fig. 6;** no figura en ningún Excel): 1 − σ_cyc = 0.3, φ_Ir = −0.6, η_x = 0.4, η_im = −0.4, im_cyc = 0.3, ν = 0.03, β_π = 1.5, β_gap = 0.5, η = 0.7, θ = 0.1, π* = 3 %. Reproduce las Fig. 4 y 6 dentro del redondeo (error máximo ≈ 0.05 p.p.). Marcarlo como "reconstruido" en la interfaz. Detalle en `docs/decisions.md` D-05 y D-15.

**Fuente de verdad de los valores:** `engine/calibrations/*.json`, generados por `engine/tools/extract_calibration.py`, y los presets de los países en `storage/countries/<ISO3>/calibration.json` (D-31). Si hay conflicto, prevalece el JSON sobre los números de este fichero.

**`bolivia`** (D-25, generado por `engine/tools/calibrate_bolivia.py` en `storage/countries/BOL/calibration.json` desde D-31; comprobar con `--check`): largo plazo con datos (WDI 2010–2024, PWT 11.0), Y^P = mediana del potencial de 2025 (HP, función de producción, Kalman sin Phillips) = 337 669 millones de Bs de 2017; σ_cyc, im_cyc, η_x y φ_Ir estimados por MCO; η = 5 (Macronia, Phillips plana); η_im, θ, β y ν del paper; π* = 5 %; r̄ = tasa activa real media. Para Bolivia, el Kalman va **sin** Phillips por defecto.

**`macronia_expanded`** (hoja ampliada MAY2017): (1 − σ̃) = 0.65, 1 − σ_cyc = 0.6, τ_cyc = 0.28, φ_C(r) = −0.4, ψ = 0.1845, φ_Icyc = 0.4, φ_Ir = −0.25,
γ = 0.18, g_cyc = −0.1, η_x = 0.72, ν = 0.03, im_cyc = 0.35, η_im = −0.72, β_π = 1.5, β_gap = 0.8, coef. efp en Taylor = 1, η = 5, θ = 0.1,
spread: base 0.01, sensibilidad al gap −0.06, sensibilidad a la tasa de política 0; π* = 4.5 %, r̄ = 2 %, Y^P = 1240. ρ (suavizado) no existe en la hoja: por defecto 0.

## Pruebas de aceptación ("golden")

`tests/test_paper_figures.py` debe reproducir:
- **Fig. 1–2** (cerrada), escenario alt(i) gp = 1 %: gap 0.7 %, π 4.0 %, r 2.8 %, GDP 16.90.
- **Fig. 1–2** (cerrada), escenario alt(ii) además r^DISC = −1 %: gap 1.1 %, π 4.6 %, r 2.3 %.
- **Fig. 4–6** (abierta), escenario alt(i) ln TT = −4 %: gap −0.55 %, π 2.2 %, r 1.3 %, q 0.7 %, X 1.21, IM 1.04.
- **Fig. 4–6** (abierta), escenario alt(ii) además efp = 4 %: gap −1.5 %, π 1.2 %, r 4.3 %, q 1.7 %.

- **Modo fijo** (hoja `Main Dashboard`, exacta), escenario alt(i) gp = 1 %: gap 0.858369 %, π 3.042918 %, r 1.957082 %, GDP 18.491651.
- **Modo fijo**, escenario alt(ii) gp = 1 % y efp = 1.2 %: gap 0.240343 %, π 3.012017 %, r 3.187983 %, GDP 18.378340.

Tolerancias: valores exactos en la cerrada y en el modo fijo (1e-9 respecto al Excel); en la abierta, la del redondeo de la figura.
Además se verifican identidades: Y = C + I + G + X − IM, suma de componentes del gap = gap, etc.

## Arquitectura (opción "c": fluidez máxima)

- **Python (`engine/`) es la referencia**: modelo, validaciones, tests, extracción de calibraciones, exportación a Excel y generación de informes PDF.
- **JavaScript (`web/assets/js/engine/`) replica las fórmulas cerradas** para recalcular en el navegador en cada movimiento de deslizador, sin llamadas al servidor.
- **Paridad obligatoria:** Python genera `tests/fixtures/golden_*.json` (muchas combinaciones de parámetros y shocks), y `web/tests/parity.html` ejecuta el motor JS contra esos datos. **Todo cambio en una fórmula se hace en los dos motores**, se regeneran los fixtures y se pasa la paridad.
- **PHP** sirve la página (`index.php`), carga los presets y hace de puente con Python solo para exportar e informar (`web/api/*.php` → `proc_open` de `.venv/bin/python -I -m engine.cli <cmd>`, con JSON por stdin y stdout). Nunca interpolar entrada del usuario en la línea de comandos.
- **Gráficos:** Plotly.js. **Ecuaciones:** KaTeX. Ambos se incluyen localmente en `web/vendor/` (funciona sin conexión).
- **Persistencia:** `localStorage` (estado actual y escenarios guardados) más importación y exportación de escenarios en JSON. Sin base de datos.

Estructura prevista:
```
engine/        model/{common,closed,open_economy,steady_state,dynamic}.py, calibrations/*.json,
               potential/{structural,inversion,filters,production_function,kalman}.py,
               export/{xlsx,report_pdf}.py, tools/extract_calibration.py, cli.py
tests/         pytest + fixtures/golden_*.json
web/           index.php, api/{export_xlsx,report_pdf,potential}.php, assets/{js,css}, content/es/*.md, vendor/, tests/parity.html
docs/          model_spec.md (todas las ecuaciones con notación del paper), decisions.md
storage/tmp/   reservado; las exportaciones no escriben ficheros temporales (D-29)
storage/countries/<ISO3>/  paquetes de país (D-31): country.json, anual.csv, trimestral.csv, calibration.json, validation.json; _staging/ para importaciones sin guardar
storage/cache/ caché compartida de descargas (PWT 11.0), se puede vaciar
```
Con un `.htaccess` se deniega el acceso web a `engine/`, `tests/`, `docs/`, `data/`, `.venv/` y `storage/`.
Unidades internas: **siempre fracciones decimales** (0.02 = 2 %). Las conversiones solo existen en la capa de presentación.

## Interfaz

- Barra superior con el selector de sección, la disposición (1, 2, 3 o 4 paneles) y el preset de calibración. Cada panel elige su sección y su gráfico de forma independiente.
- **Escenarios:** máximo 4 (base más alt 1–3), compartidos por todos los paneles y con colores y estilos de línea fijos (sólida, punteada, discontinua, …) como en el paper.
- Panel lateral de deslizadores, agrupados en: parámetros estructurales, política monetaria, fiscal, sector externo y shocks por escenario. Cada uno tiene un campo numérico, un botón de restablecer y la indicación de "valor del paper".
- Cada gráfico tiene un **desplegable de explicación detallada**: ecuaciones en KaTeX con su número del paper, intuición económica, qué desplaza la curva y qué es un movimiento a lo largo de ella. Los textos van en `web/content/es/<seccion>/<grafico>.md`.
- **Unidades seleccionables** (ajuste global con anulación por gráfico):
  - tasas en % o en puntos básicos;
  - flujos en % de Y^P o en unidades monetarias (escala Y^P editable y etiqueta de moneda);
  - tipo de cambio real como índice (base 100) o como % de desviación.
- **Exportación:** CSV (en el cliente) o Excel (con Python y openpyxl), a elección del usuario; PNG (`Plotly.toImage`) o PDF de cada gráfico; **informe PDF opcional** con parámetros, escenarios, tablas, gráficos y explicaciones.

## Catálogo de gráficos

- **Abierta:**
  - IS/RR (gap–r), Phillips (gap–π) y NX frente a q (las tres de la Fig. 5);
  - descomposición del gap por shock (a)–(f) (Fig. 4) y por demanda (C, I, G, X, IM) (Fig. 6);
  - niveles en unidades monetarias;
  - descomposición de rpx, rpim y q entre factores domésticos y externos (22', 23');
  - regla de Taylor abierta (25);
  - EML: paneles de la Fig. 7 y mapa de regiones (35);
  - barrido de estática comparativa (cualquier variable endógena frente a cualquier parámetro o shock);
  - multiplicadores;
  - panel de restricciones;
  - cuentas satélite de la hoja ampliada (etapa 11, D-30, solo flexible): balanza de pagos, deuda externa y reservas, cuentas fiscales y banco central, valor en riesgo y probabilidad de los shocks.
- **Cerrada:** IS/RR y Phillips (Fig. 2), descomposición del gap (Fig. 1) y por demanda, niveles, comparación con la abierta.
- **Estado estacionario:** K^SS, Y^SS, ω, x, ψ y c frente a sus parámetros profundos; composición del PIB de largo plazo.
- **Dinámica:** trayectorias de gap, π, r, i, q y nx a lo largo de T periodos con perfiles de shock; IS/RR por periodo; efecto de ρ y φ_Icyc.
- **PIB potencial:**
  - Vía A: Y^P frente a cada parámetro profundo.
  - Vía B: barras con el gap según Phillips, Taylor e IS, y el Y^P implícito.
  - Vía C: PIB observado frente al potencial por método, gap histórico y sensibilidad a λ del filtro HP.

## Entorno y comandos

- XAMPP: PHP 8.2 en `/opt/lampp/bin/php`. Arranque con `sudo /opt/lampp/lampp start`. Apache se ejecuta con el usuario `daemon`.
- Python 3.12 del sistema, con `python3.12-venv` ya instalado.
  - Crear el entorno: `python3 -m venv .venv && .venv/bin/pip install numpy scipy openpyxl xlrd pytest reportlab statsmodels`. `statsmodels` se usa para el filtro de Kalman de la sección 5 (se importa solo cuando se pide el Kalman: tarda ≈ 4 s).
  - `.venv/lib/python3.12/site-packages/model_viewer.pth` contiene la ruta del proyecto. Es imprescindible: con `-I` (como lo llama PHP), Python no añade el directorio actual y no encontraría `engine`. Si se recrea `.venv`, hay que volver a crearlo.
  - Ejecutar los tests: `.venv/bin/python -m pytest -q`
  - Generar los fixtures: `.venv/bin/python -m engine.cli fixtures`
  - Tras cualquier cambio en una fórmula, regenerar los fixtures (si no, `tests/test_fixtures.py` falla) y la calibración si cambia el extractor (`.venv/bin/python -m engine.tools.extract_calibration`).
  - Resolver desde la línea de comandos: `echo '{"preset":"paper_open","shocks":{"ln_tt":-0.04}}' | .venv/bin/python -m engine.cli solve`
  - PIB potencial: `echo '{"route":"C","dataset":"samples/synthetic_bolivia_like"}' | .venv/bin/python -I -m engine.cli potential` (vías A, B, C y `datasets`; formato en `engine/potential/api.py`). Por web: `POST web/api/potential.php` con el mismo JSON. `web/api/_bridge.php` es el puente genérico con Python (proc_open sin shell, límite de 2 MiB y 90 s, nunca reenvía stderr).
  - Datos de Bolivia: `.venv/bin/python -m engine.tools.fetch_bolivia download` (descarga nueva en `storage/cache/raw/BOL/<fecha>/`; copia además el cuadro 01.01.01 del INE en base 1990 desde `storage/fuentes/BOL/`, reconocido por su título, D-36) y luego `... build` (o `build --check`), que escribe el paquete `storage/countries/BOL/`. Sin descargas usa la copia congelada `tests/fixtures/bolivia_raw/`: así se restaura Bolivia tras borrarla (después, `engine.tools.calibrate_bolivia` regenera su preset). Los tests reconstruyen los CSV a partir de esa copia congelada.
  - Regenerar los datos sintéticos: `.venv/bin/python -m engine.tools.make_synthetic` (semilla fija; `tests/test_potential.py` comprueba que el fichero coincide).
- No hay Node.js: la paridad JS se comprueba abriendo `http://localhost/Model_Viewer/web/tests/parity.html`, o sin ventana:
  `timeout 60 google-chrome --headless=new --disable-gpu --no-sandbox --user-data-dir=<carpeta temporal> --virtual-time-budget=20000 --dump-dom http://localhost/Model_Viewer/web/tests/parity.html | grep -o 'PARIDAD[^<]*'`
  (debe decir "PARIDAD OK"). Los fixtures llegan al navegador a través de `web/tests/fixtures.php`, que solo acepta los nombres de su lista blanca.
- Interfaz (`web/assets/js/ui/`): `main.js` (arranque, barra superior), `store.js` (estado y localStorage), `sidebar.js`, `panels.js` (multipantalla), `plot.js`, `format.js` y `sections/{macro,steady_dynamic,potential}.js`. Gráficos de las secciones 1–2 en `sections/macro_charts.js`. Explicaciones (etapa 9): `explain.js` carga `web/content/es/<id de sección>/<id de gráfico>.md` (ids: open, closed, steady, dynamic, potential) y, si no existe, `web/content/es/comun/<id de gráfico>.md`; `markdown.js` es un intérprete propio de Markdown con KaTeX (sin librerías externas). `web/notas.html` muestra `erratas.md` ("Notas sobre el paper"). Todo gráfico nuevo necesita su `.md`: `ui_catalog.html` falla si falta. Recorrido automático del catálogo: `web/tests/ui_catalog.html` (en `--dump-dom`, con `--virtual-time-budget=150000`, debe imprimir "CATALOGO OK"). Prueba visual sin ventana: `web/tests/ui_smoke.html?case=1..8` (prepara un estado y abre la app) y `web/tests/ui_probe.html?case=N&click=Calcular` (en `--dump-dom` imprime `SONDA {…}` con desbordamientos, errores JS y avisos). Kalman: la persistencia del ciclo está acotada en 0,95 (D-26). Exportaciones (etapa 10, D-29): `export.js` lee los datos de lo que dibuja cada panel (trazas de Plotly y tablas HTML), genera el CSV en el cliente y envía Excel y PDF a `web/api/export_xlsx.php` y `report_pdf.php` (→ `engine.cli export`, `engine/export/{common,xlsx,report_pdf,api}.py`, con fuentes en `engine/export/fonts`). Cada panel tiene el menú «Exportar»; la barra superior tiene «Informe PDF / Excel…». Python recalcula los resultados y comprueba la paridad con el navegador. Prueba: `web/tests/export_test.html` (en `--dump-dom`, con `--virtual-time-budget=250000`, imprime "EXPORT OK"). Con 3–4 paneles, los controles de cada gráfico se pliegan tras el botón «⚙ Controles» (`panels.js`, clase `controls-open`) y se superponen al gráfico; la cabecera usa nombres cortos. Las trayectorias de la dinámica pasan a 2 columnas, y la sensibilidad a ρ/φ_Icyc se pone lado a lado, cuando falta alto.
- Motor JS (`web/assets/js/engine/`): `params.js` (parámetros, shocks, coeficientes), `checks.js` (avisos), `model.js` (cerrada, flexible, fija, ampliada, `solve`, `flatten`), `dynamic.js`, `analysis.js`, `steady_state.js`, `normal.js` y `accounts.js`. Cada uno replica el módulo Python del mismo nombre, con el mismo orden de operaciones.
- Etapa 11 (D-30): shock `ka` (cuenta financiera; solo flexible, `with_capital_account`) y `fx_res` (intervención; solo cuentas). Cuentas satélite y VaR de la hoja ampliada en `engine/model/{accounts,normal}.py` = `accounts.js`/`normal.js`; parámetros en el bloque `accounts` del preset (Macronia por defecto; `state.accounts`; grupo «Cuentas satélite y riesgo» de la barra lateral). Gráficos de la sección 1 (solo flexible): `bop`, `extdebt`, `fiscalcb`, `risk`, `riskprob` (`sections/accounts_charts.js`). Tests: `tests/test_accounts.py` (transcripción literal celda a celda con indicadores para cada errata de la hoja) y `golden_accounts.json` en la paridad. Capturas: `ui_smoke.html?case=9|10`.
- Etapa 12 (entrega): ayuda en `web/ayuda.html?doc=manual|test` (lista blanca) con `web/content/es/manual.md` (manual de usuario) y `manual_test.md` (recorrido guiado con valores esperados y casillas guardadas en localStorage); menú «Ayuda ▾» en la barra superior (`main.js`, `details.help-menu`) con manual, manual de test, notas sobre el paper, lista de errores, decisiones y errores del desarrollo. Estos dos últimos se leen de `docs/` a través de `web/api/doc.php` (lista blanca `decisiones|desarrollo`, solo lectura, sin copias); `ayuda.html?doc=decisiones#D-15` salta a esa decisión. Las páginas de ayuda solo tienen «← Volver a la aplicación» en su barra. `ui_catalog.html` comprueba también su KaTeX. Si cambia un valor de referencia (presets, fórmulas), revisar las tablas de `manual_test.md`. Rendimiento: `web/tests/perf.html` mide el redibujado de cada gráfico separando cálculo (criterio < 16 ms por panel) y dibujo de Plotly. Con `--virtual-time-budget` el reloj no avanza (todo mide 0 ms): usar un navegador normal o `.venv/bin/python tests/cdp_eval.py URL --until EXPR --value EXPR` (cliente DevTools mínimo, Chrome sin ventana en tiempo real).
- Instalación en otro ordenador (Windows/PowerShell y Linux): `instalacion.md` y `requirements.txt` (versiones probadas). `_bridge.php` tiene una rama para Windows (`.venv\Scripts\python.exe`, sin `stream_select`), aún no probada en un Windows real.
- Etapa 13 (D-31, terminada; plan en `docs/ROADMAP.md`): datos de otros países. Manual: §8 de `manual.md`; recorrido: T13 de `manual_test.md`.
  - Paquetes de país en `storage/countries/<ISO3>/`; identificadores `countries/<ISO3>/<nombre>`, validados contra la lista de paquetes (nunca rutas del usuario). Solo Python escribe allí.
  - Importación por código ISO3 (WDI, WEO, PWT con caché en `storage/cache/`) o por CSV con plantilla; un asistente pide moneda, `S_nominal`, régimen, rupturas, π*, inicio, α y Kalman con o sin Phillips.
  - Validación en 3 niveles (`engine/countries/validate.py`, `validate_package(meta, files, preset=None)` → informe JSON con `ok`, `items` [nivel, etapa, código, fichero, columna, periodos, mensaje, pista], `datasets` [métodos disponibles] y `model`): estructura (bloquea el guardado), plausibilidad y coherencia con el modelo (avisan). Umbrales ajustados con los datos de Bolivia, que pasan sin errores (1 aviso legítimo en la serie trimestral: 2020T2–T3; antes de D-36 eran 3). Tests: `tests/test_validate.py`, `tests/test_countries.py`.
  - Descarga: `.venv/bin/python -m engine.tools.fetch_country PER [--report] [--save] [--force]` deja un borrador en `_staging/` (o lo guarda con los valores sugeridos). Caché: `storage/cache/raw/<ISO3>/<fecha>/` y `storage/cache/pwt/pwt110_paises.json` (extracto de la PWT; el xlsx no se guarda). Tests sin conexión: `tests/test_fetch_country.py` (usa la descarga congelada de Bolivia y `tests/fixtures/pwt110_bol.json`).
  - Calibración (13.4): `engine/countries/calibrate.py` (`calibrate_country(meta, ds, spec)`; el método de D-25 generalizado, con el valor del paper y su razón si falta una serie, y `estimation.warnings`). `calibrate_bolivia.py` es ese módulo con los textos de Bolivia y da el mismo JSON byte a byte. CLI: `.venv/bin/python -m engine.tools.calibrate_country PER [--check|--report|--remove]`. Presets de país: id `bolivia` o `country_<iso3>`, clave `country` {iso3, name, units, S_nominal}; `params.preset_ids()`/`load_preset()`, `index.php` y `main.js` (países primero) los incluyen; no pueden tapar un preset fijo. `engine.cli fixtures` usa la copia congelada (MV_COUNTRIES_DIR). Tests: `tests/test_country_calibration.py`.
  - API (13.5): `web/api/countries.php` → `engine.cli countries` → `engine/countries/api.py` (acciones en lista blanca: list, get, template, download, upload, upload_package, update, validate, save, discard, delete, export, calibrate, rate_options, remove_calibration, cache; formato en el docstring). Cuerpo hasta 12 MiB; plazos por acción (download 180 s, save/validate/calibrate 150 s). `export` devuelve el zip como descarga binaria. Los errores explicables vuelven como `{"ok": false, "error": mensaje en español}`. Tiempos por web: descarga 5 s (35 s la primera vez, por la PWT), validar con calibración ≈ 7 s. Permisos: ACL de `daemon` y `edu` en `storage/countries` y `storage/cache` (ya aplicadas). Tests: `tests/test_countries_api.py`.
  - Interfaz (13.6): `web/assets/js/ui/countries.js`. La barra superior tiene «País:», «Importar…» (asistente de 5 pasos: origen, valores del modelo, verificación, países guardados, guardar) y «Gestionar…». Tras guardar, la página se recarga con `store.pendingPreset`. Sin países, la sección 5 muestra `.no-country` con «Importar un país…». `window.__mv.openWizard/openManager`. Prueba: `web/tests/countries_test.html` (en `--dump-dom`, con `--virtual-time-budget=400000`, imprime "PAISES OK"). Crea y borra ZZT, y exporta, borra y restaura Bolivia desde el zip; con `?skipdelete=1` no toca Bolivia.
  - Varios países guardados a la vez (selector «País»). Al importar uno nuevo se propone guardar o borrar el actual (borrado real, con confirmación y exportación previa opcional). Calibración para las secciones 1–4 opcional al guardar; presets dinámicos.
  - Sin países: secciones 1–4 con los presets del paper; sección 5 solo con datos sintéticos (etiquetados) y aviso para importar uno.
  - Los tests usan una copia congelada de Bolivia en `tests/fixtures/`: borrar Bolivia en la interfaz no debe romper ningún test.
- Etapa 14 (D-32, terminada; plan en `docs/ROADMAP.md`): tasa de interés para r̄ en otros países. Manual: «Tasa para r̄» en §8 de `manual.md`; recorrido: T13 de `manual_test.md`.
  - Descarga: tasa de política del BIS (`WS_CBPOL`, mensual → media anual, mínimo 6 meses; zona del euro: BCE desde el año de entrada) como columna `i_pol`; no se añade si el BIS no tiene el país (Bolivia).
  - `country.json` → `r_bar_source`: `auto` (por defecto en países nuevos: política si hay ≥ 8 años, si no pasiva, si no activa), `policy`, `deposit`, `lending`, `implied` (r̄ = α(1−τ)δ/ψ − δ, ec. 45), `manual` (`r_bar_manual`). Sin el campo = `lending` (Bolivia y países anteriores: sin cambios; Bolivia idéntica byte a byte).
  - La misma serie se usa en la regresión de la inversión y en la vía B (Taylor). El informe de calibración trae la tabla comparativa de todas las opciones.
  - Código: `calibrate.py` (`rate_options`, `auto_rate_source`, `market_series`, `options_from_preset`); acción `rate_options` y `calibrate` con `r_bar_source`/`r_bar_manual` en `api.py`; `rateChooser` en `countries.js` (paso 3 del asistente y «Recalibrar…»); vía B en `potential/api.py` (`_rate_series`, respuesta `i_series`). La descarga sin datos del BIS no añade la columna `i_pol`. Bolivia: `legacy_report` en su SPEC (sin tabla mientras use la activa). Tests: `test_fetch_country.py`, `test_country_calibration.py`, `test_countries_api.py` (BIS congelado: `tests/fixtures/bis_cbpol_PE.csv`).
- Etapa 15 (D-33, terminada; plan en `docs/ROADMAP.md`): datos mensuales, países del euro y estacionalidad. Manual: §8 de `manual.md` («Series mensuales», «Países de la zona del euro», «Estacionalidad»); recorrido: T13 de `manual_test.md`.
  - **CSV mensuales:** se agregan a trimestrales al subirlos (`engine/countries/monthly.py`: `aggregate(text, flows)`, `is_monthly`, `summary_text`, `MonthlyError`). Flujos: suma o media; tasas: media; K: último mes; solo trimestres completos. Cabecera `# agregado_de: mensual` / `# agregacion:`. Se guarda solo la trimestral.
  - **API:** `upload` con `flows` por fichero y `dataset` para volver a agregar la misma serie; respuesta `aggregated` y `extra.aggregations`; aviso informativo `from_monthly` en la verificación. Asistente: selector de flujos y recuadro «Series convertidas de mensual a trimestral» (`countries.js`). Tests: `tests/test_monthly.py`, `test_countries_api.py` y `countries_test.html`.
  - **Euro:** `fetch_country.euro_suggestions` (`EURO_JOIN`): régimen fijo desde la entrada y ruptura en ese año, en la descarga y con CSV.
  - **Estacionalidad:** `validate.seasonal_test` / `_seasonality` (Δln x sobre ficticias trimestrales; aviso si R² ≥ 0,25 y p < 0,01) para Y, C, G, I, Itot, X e IM; con Bolivia, su `Y` no avisa y su `Y_nsa` sí.
- Etapa 16 (D-35, terminada; plan en `docs/ROADMAP.md`): importador general de datos con asistente. Manual: «Importar datos de otras fuentes» en §8 de `manual.md`; recorrido: T13 de `manual_test.md`.
  - Cadena: `engine/countries/tabular.py` (lee CSV/TXT, xlsx y xls con xlrd; títulos, notas, periodos en filas o columnas, «;», coma decimal, %) → `periods.py` (años, trimestres, meses en español, fechas, formato anidado del INE, marcas «(p)») → `mapping.py` (`propose`: columna, escala, transformación y avisos; `build_csv`) → `merge.py` (`preview`/`merge` por periodo; modos fill (por defecto), splice, replace, skip; si los niveles difieren > 2 % se propone skip; procedencia `# importado_N:` en la cabecera; `strip_imports`/`reapply_imports`).
  - API: acciones `import_inspect`, `import_preview`, `import_apply` (`engine/countries/import_data.py`); sobre un país guardado crean un borrador que se guarda con `save` + `replace`. Interfaz: `web/assets/js/ui/import_data.js` («Importar datos…» en «Gestionar» y en el paso 2 del asistente).
  - Bolivia admite datos importados: `fetch_bolivia build --check` compara solo sus columnas automáticas e informa de las importadas, y `build` las conserva. Ficheros originales del usuario en `storage/fuentes/<ISO3>/` (la aplicación no los toca); copias de prueba en `tests/fixtures/fuentes/`.
  - Tests: `tests/test_tabular.py`, `test_import_mapping.py`, `test_import_merge.py`, `test_import_api.py` y el recorrido del importador en `countries_test.html`.
- El proyecto pertenece a `edu`. `storage/tmp`, `storage/countries` y `storage/cache` necesitan permisos de escritura para Apache (`daemon`): dar el comando al usuario cuando se cree esa carpeta.

## Convenciones

- Cada función del modelo lleva en su docstring o comentario el número de ecuación del paper.
- Nombres de parámetros iguales en Python, JS y JSON (`sigma_cyc`, `phi_Ir`, `eta_x`, `eta_im`, `im_cyc`, `nu`, `theta`, `beta_pi`, `beta_gap`, `eta`, `r_bar`, `pi_star`, `Y_P`, …), con un diccionario de símbolos LaTeX en `engine/calibrations/symbols.json`.
- Python: funciones puras sin estado global; `@dataclass(frozen=True)` para parámetros y shocks. JS: módulos ES sin framework y sin paso de compilación.
- Ninguna librería se carga desde CDN en producción.
