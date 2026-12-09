# Manual de test: recorrido por la aplicación

Este recorrido comprueba, a mano y en unos 45 minutos, que cada parte de la aplicación funciona y da los valores del paper y de las hojas de Excel.
- **Casillas.** Marca cada una al comprobarla. Las marcas se guardan en este navegador; «Desmarcar todo» las borra.
- **Formato de los valores esperados.** Se muestran como en la interfaz: unidades globales por defecto (%, % de Y^P, índice base 100), con coma decimal.
- **Tolerancias.** Las cifras de las hojas de Excel deben coincidir exactamente en los decimales mostrados. Las de la economía abierta, dentro del redondeo de las figuras del paper.

Para empezar desde cero, pulsa **«Restablecer»** en la barra superior antes de cada bloque. Si se indica un preset, elígelo en «Preset» y confirma.

---

## T0. Arranque

- [ ] La aplicación abre en `http://localhost/Model_Viewer/web/` sin mensajes de error.
- [ ] La barra superior muestra Sección, Paneles (1–4), País (con «Importar…» y «Gestionar…»), Preset, Unidades y los botones de informe, exportación y ayuda.
- [ ] La barra lateral muestra «Escenarios y shocks» y los grupos de parámetros.
- [ ] Opcional: abre la consola del navegador (F12). No debe haber errores en rojo durante todo el recorrido.

---

## T1. Economía cerrada: Fig. 1–2 (valores exactos del Excel)

Preset **Paper — economía cerrada**; sección **Cerrada**; gráfico **Tabla de resultados**. Los escenarios Alt. 1 (alt(i), gp = 1 %) y Alt. 2 (alt(ii), además r^DISC = −1 %) se cargan con el preset.

| Variable | Base | Alt. 1 | Alt. 2 |
|---|---|---|---|
| Brecha de producto | 0,00 % | 0,68 % | 1,09 % |
| Inflación π | 3,00 % | 3,97 % | 4,55 % |
| Tasa real r | 2,00 % | 2,82 % | 2,32 % |
| Y (nivel) | 16,79 | 16,90 | 16,97 |

- [ ] La tabla muestra esos valores. El paper redondea así: gap 0,7 y 1,1; π 4,0 y 4,6; r 2,8 y 2,3; PIB 16,90.
- [ ] **IS / RR (Fig. 2):** en Alt. 1 la IS se desplaza a la derecha; en Alt. 2, además, la RR baja. Los equilibrios son puntos sobre las curvas.
- [ ] **Gap por shock (Fig. 1):** en Alt. 1 aparece solo la barra fiscal; en Alt. 2, la fiscal y la monetaria. El rombo negro es la suma.
- [ ] Al abrir **«Explicación»** se ven las ecuaciones con KaTeX (no texto con `$`) y su número del paper.

---

## T2. Economía abierta, tipo flexible: Fig. 4–6

Preset **Paper — economía abierta**; sección **Abierta**; régimen **Flexible**; **Tabla de resultados**. Alt. 1 es ln TT = −4 % y Alt. 2 añade efp = 4 %.

| Variable | Base | Alt. 1 | Alt. 2 |
|---|---|---|---|
| Brecha de producto | 0,00 % | −0,55 % | −1,52 % |
| Inflación π | 3,00 % | 2,22 % | 1,22 % |
| Tasa real r | 2,00 % | 1,33 % | 4,35 % |
| Tipo de cambio real q (índice) | 100,0 | 100,7 | 101,7 |
| X (nivel) | 1,45 | 1,21 | 1,29 |
| IM (nivel) | 1,12 | 1,04 | 0,91 |

- [ ] La tabla coincide con la de arriba. El paper da gap −0,55 y −1,5; π 2,2 y 1,2; r 1,3 y 4,3; q 0,7 y 1,7; X 1,21; IM 1,04.
- [ ] Junto al corto plazo aparece el distintivo **«reconstruido»** (por ejemplo, en η_x): estos parámetros no figuran en ningún Excel.
- [ ] **Gap por shock (Fig. 4):** en Alt. 2 el efp se reparte en dos barras, «vía tasa de interés» y «vía tipo de cambio».
- [ ] **Gap por demanda (Fig. 6):** las barras C, I, G, X y −IM suman el gap (rombo negro).
- [ ] **NX frente a q (Fig. 5):** las rectas tienen pendiente positiva (Marshall-Lerner estrecha) y cada equilibrio está sobre su recta.
- [ ] **Marshall-Lerner ampliada (Fig. 7)** y **Mapa de regiones EML** se dibujan. El punto de la calibración actual está marcado en el mapa.

---

## T3. Economía abierta, tipo fijo (hoja *Main Dashboard*, exacta)

Preset **Tipo de cambio fijo**; sección **Abierta**; régimen **Fijo**; **Tabla de resultados**.

| Variable | Base | Alt. 1 (gp = 1 %) | Alt. 2 (+ efp = 1,2 %) |
|---|---|---|---|
| Brecha de producto | 0,00 % | 0,86 % | 0,24 % |
| Inflación π | 3,00 % | 3,04 % | 3,01 % |
| Tasa real r | 2,00 % | 1,96 % | 3,19 % |
| Y (nivel) | 18,33 | 18,49 | 18,38 |

- [ ] Coincide. En la hoja: gap 0,858 / 0,240; π 3,043 / 3,012; r 1,957 / 3,188; PIB 18,492 / 18,378.
- [ ] Al cambiar el régimen del panel a **Flexible** con los mismos escenarios, los resultados cambian: es la comparación de regímenes.

---

## T4. Deslizadores, escenarios y avisos

Preset **Paper — economía abierta**; gráfico **IS / RR**.

- [ ] Al mover el deslizador **β_π** (política monetaria), las curvas se redibujan con fluidez mientras se arrastra.
- [ ] La fila modificada se resalta y **↺** devuelve el valor del preset (1,5).
- [ ] Al escribir un valor en el campo numérico (por ejemplo, 2) y pulsar Intro, el deslizador salta a ese valor.
- [ ] Selecciona la pestaña **Alt. 3** y actívala con su casilla. Pon **gp = 1 %**: aparece una cuarta curva, verde y con raya-punto.
- [ ] «Quitar todos los shocks de este escenario» deja Alt. 3 igual que la Base.
- [ ] Pon **η_x = 0** y **η_im = 0** (sector externo). El distintivo del panel muestra avisos y **«Panel de restricciones»** los explica. El cálculo no se bloquea. Restablece después.

---

## T5. Estado estacionario (Parte V)

Preset **Paper — economía abierta**; sección **Est. estacionario**.

- [ ] La tabla de **ratios de largo plazo** da Y^SS ≈ 18,334, K/Y ≈ 3,643, x ≈ 0,0791 y ψ ≈ 0,1821.
- [ ] **Variable frente a parámetro:** elige Y^SS frente a A_N. La curva es creciente y el punto actual corresponde a 18,334.
- [ ] Con el preset **Paper — economía cerrada:** K^SS ≈ 61,153 e Y^SS ≈ 16,787.

---

## T6. Dinámica (Apéndice)

Preset **Paper — economía abierta**; sección **Dinámica**; gráfico **Trayectorias tras un shock** (perfil por defecto: ln TT −4 %, AR(1), persistencia 0,6).

- [ ] Las trayectorias de gap, π, r y q vuelven a cero a medida que el shock se disipa.
- [ ] En el grupo «Dinámica», pon **ρ = 0,5**: aparece un aviso informativo de **dinámica oscilante** (λ ≈ −0,53).
- [ ] Con **ρ = 0,7** el aviso pasa a **dinámica explosiva** (λ ≈ −4,3): la trayectoria diverge (D-20). Restablece después.
- [ ] Con el preset **Macronia** y ρ = 0,7 no hay aviso: η = 5 estabiliza la dinámica.
- [ ] **Efecto de ρ y φ_Icyc** dibuja las curvas de sensibilidad.

---

## T7. Macronia: modelo ampliado y cuentas satélite

Preset **Macronia**; sección **Abierta**; régimen **Flexible**.

- [ ] **Tabla de resultados:** en la Base, π = 4,50 %, r = 2,00 %, Y = 1 240,00 (columna W de la hoja).
- [ ] **Deuda externa y reservas** (Base): tipo de cambio nominal S = 3,1040 y deuda externa / PIB = 30,6 %.
- [ ] **Cuentas fiscales y banco central** (Base): ingresos 18,00 % y deuda pública 53,9 % del PIB.
- [ ] **Riesgo externo: valor en riesgo:** barras del VaR 1 %:
  - efp ≈ −4,65 %;
  - ln TT ≈ −4,48 %;
  - doble golpe con ρ = −0,2 ≈ −6,34 %;
  - doble golpe con ρ = −0,4 ≈ −8,20 %.
- [ ] Activa **Alt. 1** (casilla de su pestaña; el preset Macronia solo trae la Base) y pon **Flujos de la cuenta financiera ka = 1 %**. En la tabla de resultados, NX / Y^P pasa de −1,45 % a **−2,45 %**: cae exactamente en ka. La moneda se aprecia ligeramente: con «Tipo de cambio real: % de desviación», q = −0,04 %.
- [ ] En ese mismo escenario, la **Balanza de pagos** muestra una **Δ reservas** nula: el tipo es flexible.
- [ ] Pon **Intervención cambiaria = −0,5 %** en Alt. 1. La barra Δ reservas es negativa, y en «Fiscal y banco central» la fila **Esterilización** es positiva.
- [ ] Cambia el régimen del panel a **Fijo**: los gráficos de cuentas muestran el mensaje «se calculan con tipo de cambio flexible».
- [ ] Sección **Cerrada** con Macronia: aviso informativo de que las extensiones del modelo ampliado se toman como 0.
- [ ] Abre el grupo **«Cuentas satélite y riesgo (hoja Macronia)»** de la barra lateral. Al subir **σ_efp** de 3,5 % a 7 %, la barra efp del VaR se duplica.

---

## T8. PIB potencial de Bolivia (sección 5; requiere Python)

Preset **Bolivia 2025**; sección **PIB potencial**.

- [ ] **Vía C** con los datos anuales de Bolivia (`countries/BOL/anual`) y el inicio vacío (se usa el sugerido, 1990). Pulsa «Calcular» (el Kalman tarda unos segundos). En 2025, el potencial de cada método es:
  - filtro HP ≈ 341 200;
  - función de producción ≈ 333 900;
  - Kalman ≈ 337 700.

  La mediana de los tres, 337 669, es la Y^P del preset.
- [ ] Las franjas de **ruptura estructural** (2012 y 2026) aparecen en «PIB observado y potencial», con su aviso.
- [ ] **Sensibilidad a λ (HP)** dibuja varias curvas de gap.
- [ ] **Proyecciones (D-34):** elige la serie «con proyecciones del FMI» (`countries/BOL/anual_con_proyecciones`) y pulsa «Calcular».
  - En «PIB observado y potencial», 2026–2031 aparece sombreado en gris con el rótulo «Proyección (no observado)», y la línea negra se llama «PIB observado y proyectado». Al pasar el ratón sobre esos años se lee «(proyección)».
  - Aparece el aviso «Los periodos 2026–2031 son proyecciones…».
  - La tabla titula «Y^P 2025» (no 2031): HP ≈ 328 300 y función de producción ≈ 333 900. Una nota da el Y^P de 2031 (HP ≈ 332 000), solo como información.
- [ ] Elige un conjunto **sintético** (`samples/synthetic_bolivia_like`): aparece la franja roja «DATOS SINTÉTICOS — no son datos reales de ningún país».
- [ ] **Vía B** (año 2024): se ven tres barras de gap (Phillips, Taylor e IS) y el Y^P implícito de cada una.
- [ ] **Vía A** con el preset **Paper — economía abierta**: Y^P = 18,334.
- [ ] Pulsa **«Usar»** en la fila de un método (gráfico «C · Tabla y «Usar este Y^P»»; por ejemplo, HP). En la tabla de resultados de la sección Abierta cambian los niveles (Y, C…) y no los porcentajes. Luego restablece.

---

## T9. Multipantalla y unidades

- [ ] Con **Paneles: 4**, cada panel elige su sección y gráfico. Por ejemplo: IS/RR abierta, Phillips cerrada, Dinámica y Balanza de pagos.
- [ ] Con 3–4 paneles, los controles se pliegan tras **«⚙ Controles»** y la cabecera usa nombres cortos.
- [ ] Al mover un deslizador se actualizan **los cuatro paneles** a la vez.
- [ ] Unidades globales **Tasas: puntos básicos**: π de la Base se muestra como 300 pb.
- [ ] **Flujos: unidades monetarias**, con la etiqueta «millones de Bs de 2017» y el preset Bolivia: las contribuciones al gap aparecen en millones de Bs.
- [ ] **Tipo de cambio real: % de desviación**: en el paper abierto, q de Alt. 1 se muestra como 0,67 %.
- [ ] Las **«Unidades»** de un panel anulan las globales solo en ese panel.

---

## T10. Persistencia, importar y exportar escenarios

- [ ] Cambia un parámetro y recarga la página (F5): el estado se conserva (preset, paneles, escenarios, unidades).
- [ ] **«Exportar escenarios»** descarga un JSON. Pulsa «Restablecer» y luego **«Importar»** con ese fichero: vuelve el estado anterior.
- [ ] Importar un fichero que no sea JSON muestra un mensaje de error y no rompe la aplicación.

---

## T11. Exportaciones (requieren Python para Excel y PDF)

Preset **Paper — economía abierta**, 2 paneles: IS/RR y Tabla de resultados.

- [ ] **Exportar → Datos CSV (Excel en español):** el fichero se abre en Excel con columnas separadas y coma decimal; las líneas «#» describen el gráfico.
- [ ] **Exportar → Datos Excel (.xlsx):** hojas «Información», «Parámetros», «Escenarios», «Resultados flexible» y la del panel. La hoja «Información» indica la **paridad** navegador–Python.
- [ ] **Imagen PNG** y **PDF del gráfico** se descargan y se ven bien.
- [ ] **«Informe PDF / Excel…» → Generar informe PDF:** portada, parámetros, escenarios, resultados, gráficos de los paneles y explicaciones con las fórmulas legibles.

---

## T12. Explicaciones, notas y ayuda

- [ ] Abre la explicación de 3 gráficos de secciones distintas: las fórmulas se ven bien y citan el número de ecuación.
- [ ] El menú **«Ayuda ▾»** de la barra superior muestra seis opciones. Cada una abre su página, cuya barra superior solo tiene «← Volver a la aplicación», que devuelve a la aplicación con el mismo estado.
- [ ] **«Manual de usuario»** abre el manual.
- [ ] **«Notas sobre el paper»** abre el índice y las notas, de la 1 a la 15.
- [ ] **«Lista de errores»** abre la lista exhaustiva (partes A a E). Sus enlaces «Decisiones de modelización» y «Errores y correcciones del desarrollo» abren esos registros.
- [ ] **«Decisiones (D-xx)»** muestra de D-01 a D-36; la dirección `ayuda.html?doc=decisiones#D-15` salta directamente a D-15.

---

## T13. Datos de otros países (requiere Python; la descarga, conexión a internet)

Empieza con Bolivia como único país guardado.

- [ ] **«Gestionar…»** lista Bolivia con su calibración y el espacio que ocupa. **«Exportar»** descarga `pais_BOL_<fecha>.zip`: guárdalo, sirve para restaurarla al final.
- [ ] **«Importar…» → «Subir CSV»:** descarga la plantilla, sustituye todas las comas por «;» (como guarda Excel en español) y súbela con el código **TST**. Tras «Subir y verificar» y «Verificar», el paso 3 muestra «✖ Hay errores» y «Siguiente →» está desactivado. Pulsa «Cancelar».
- [ ] **«Importar…» → «Descargar por código ISO3»** con **PER**. El paso 2 muestra los valores del modelo con sus sugerencias (moneda, tipo de cambio nominal, α, año de inicio, π*…), y «Tasa para r̄» = «Automática», con la sugerencia «la tasa de política del BIS (2004–2025)».
- [ ] Pulsa «Verificar»: el paso 3 dice «✔ Sin errores», con avisos. Pulsa **«Comprobar con una calibración de prueba»** (≈ 10 s). Aparece la tabla **«Tasa para r̄»** con seis opciones. Con datos de diciembre de 2026:

  | Opción | r̄ | Años | ψ de largo plazo |
  |---|---|---|---|
  | Automática → tasa de política (marcada) | ≈ 0,6 % | 20 | ≈ 0,41 |
  | Pasiva | ≈ 0,5 % | 17 | ≈ 0,42 |
  | Activa | ≈ 14,2 % | 17 | ≈ 0,11 |
  | Implícita | ≈ 4,9 % | ec. 45 | ≈ 0,22 (= la observada) |

  Entre los avisos está el de ψ (≈ 0,41 frente a ≈ 0,22 observada), con la pista de la tasa implícita.
- [ ] Marca **«Implícita por la inversión observada»** y pulsa **«Usar la opción marcada y recalibrar»**. La tabla marca ahora la implícita y el aviso de ψ desaparece.
- [ ] El paso 4 lista Bolivia con «Guardar» marcado por defecto. Déjalo así.
- [ ] El paso 5 guarda con calibración. Tras «Cerrar y recargar»:
  - «País» muestra Perú;
  - el preset es «Perú … (calibración propia, D-31)»;
  - la sección 5 usa `countries/PER/anual`.
- [ ] **«Gestionar…» → «Recalibrar…»** en Perú muestra la tabla con la implícita marcada. Elige **«Tasa activa»** y pulsa «Recalibrar»: el mensaje indica r̄ ≈ 14,2 %. Vuelve a dejar la implícita.
- [ ] En **Bolivia**, «Recalibrar…» marca la **tasa activa**. Su opción «Tasa de política» está desactivada (el BIS no la publica) y «Automática» apunta a la pasiva. Pulsa «Cancelar».
- [ ] Sección **PIB potencial**, **vía B** con los datos de Perú (2024): el pie dice «i (tasa de política monetaria (BIS), D-32) = …» y aparece el aviso informativo correspondiente. Con Bolivia, el pie dice solo «i = …».
- [ ] **Serie mensual (D-33).** Prepara en una hoja de cálculo un CSV con las columnas `periodo,Y,pi` y los meses `2020-01` a `2023-12` (48 filas), con Y = 100 y pi = 0.03 en todas, y guárdalo con coma como separador. «Importar…» → «Subir CSV» con el código **TST**, este fichero y los flujos en «suma». El paso 2 muestra el recuadro «Series convertidas de mensual a trimestral»: `trimestral.csv ← <tu fichero>`, «convertida en trimestral 2020Q1 – 2023Q4 (16 trimestres)», «Suma: Y.» y «Media: pi.».
  - Cambia «Flujos» a «media de los tres meses»: el recuadro dice ahora «Media: Y, pi.» y sigue habiendo una sola serie `trimestral.csv`.
  - Borra la fila `2023-12` del fichero y súbelo otra vez como serie nueva: aparece «Trimestres incompletos descartados en los extremos: 2023Q4.». Pulsa «Cancelar».
- [ ] **Estacionalidad (D-33).** Copia `storage/countries/BOL/trimestral.csv`, borra la columna `Y` y renombra `Y_nsa` a `Y`. Súbelo con el código **TST** (con fuente y unidades) y pulsa «Verificar»: entre los avisos está «Y parece sin desestacionalizar: el trimestre del año explica el 73 % de sus variaciones (prueba F, p = 0,000; …)», con la pista de llamarla `Y_nsa`. Con el `trimestral.csv` original de Bolivia no aparece. Pulsa «Cancelar».
- [ ] **Zona del euro (D-33, con conexión).** «Importar…» → «Descargar por código ISO3» con **ESP**. En el paso 2, «Régimen cambiario actual» = «fijo», con la sugerencia «Zona del euro desde 1999: el BCE fija la tasa para toda la zona…», la descripción «Miembro de la zona del euro desde 1999…» y «Rupturas (anual)» = 1999. Pulsa «Cancelar» (o guárdalo, si quieres conservar España).
- [ ] **Importar datos: Excel del INE (D-35).** «Gestionar…» → **«Importar datos…»** en Bolivia, con `storage/fuentes/BOL/020201_corrientes.xlsx` (PIB por tipo de gasto a precios corrientes; si no lo tienes, `tests/fixtures/fuentes/ine_bol_pib_gasto_corrientes.xlsx`). El resumen dice:
  - el título «BOLIVIA: PRODUCTO INTERNO BRUTO A PRECIOS CORRIENTES POR TIPO DE GASTO…»;
  - «trimestral, 1990Q1 – 2024Q4 (140)», «Formato anidado: se descartan 35 filas de año (totales anuales)» y las marcas «(p)».

  «Unidades» viene rellena con «En miles de bolivianos». Escribe la fuente y pulsa «Siguiente →».
- [ ] **Columnas:** G, C, I, X, IM e Y propuestas, con el aviso «A precios corrientes: el modelo usa volúmenes…»; «Variación de existencias» queda en «— ignorar —».
- [ ] **«Vista previa →»:** destino «trimestral (fusionar)». G, C, I, X e IM: «no (nueva)», 140 celdas nuevas, modo «rellenar huecos». Y: «sí», 0 celdas nuevas, 140 comunes (la trimestral de Bolivia va de 1990 a 2025, D-36), cociente ≈ 0,0019, el aviso «rellenar mezclaría niveles distintos…» y el modo **«no importar»**.
- [ ] **«Aplicar y verificar →»:** el informe dice «✔ Sin errores», con avisos de que C, G, I, X e IM parecen sin desestacionalizar. Pulsa **«Cancelar»**: Bolivia queda como estaba (`fetch_bolivia build --check` sigue «al día», sin datos importados).
- [ ] **Tabla de variaciones:** repite con `storage/fuentes/BOL/020102_constantes.xlsx` (variación acumulada a precios constantes). Todas las columnas quedan en «— ignorar —» con el aviso «La tabla da variaciones (%), no niveles: no sirve para …», y «Vista previa →» está desactivado. Pulsa «Cancelar».
- [ ] **CSV mensual en español:** crea `ipc.csv` con la primera línea «Índice de precios al consumidor», después `Mes;Inflación interanual (%)` y 24 filas de `ene-24;2,0` a `dic-25;3,1` (cualquier valor con coma decimal). «Importar datos…» en Bolivia:
  - el resumen dice «mensual, 2024-01 – 2025-12 (24)»;
  - la columna se propone como **pi** con escala 0,01 y transformación «ninguna» (es una tasa, no un índice: error 64);
  - en la vista previa: «Serie mensual 2024-01 – 2025-12 (24 meses) convertida en trimestral 2024Q1 – 2025Q4 (8 trimestres).», «Media: pi.», pi «no (nueva)» con 8 celdas nuevas y periodos nuevos 2025Q3..2025Q4.

  Pulsa «Cancelar». Opcional: guárdalo con «Guardar en Bolivia». El `--check` dice entonces «al día (con datos importados: pi 2024Q1..2025Q4 [fill])». Para deshacerlo, restaura el zip del primer paso.
- [ ] **Desde el asistente:** en el paso 2 de una importación nueva (p. ej. TST con un CSV de la plantilla), el botón «Importar de un Excel o CSV de otra fuente…» abre el mismo diálogo y termina con **«Volver al asistente»**. Pulsa «Cancelar» en el asistente.
- [ ] **«País» → Bolivia:** la aplicación pregunta si se carga también su calibración. Al aceptar, el preset pasa a «Bolivia 2025».
- [ ] **«Gestionar…» → «Borrar»** en Perú pide confirmación. Después, Perú desaparece del selector y de la lista de presets.
- [ ] **Opcional, con el zip del primer paso:** borra Bolivia en «Gestionar…».
  - La sección 5 muestra «No hay ningún país cargado», con «Importar un país…», y solo ofrece los datos sintéticos.
  - Las secciones 1–4 siguen con los presets del paper.

  Para restaurarla: «Importar…» → «Restaurar una copia (zip)» con el fichero exportado → «Guardar». Bolivia vuelve con su preset «Bolivia 2025».

---

## T14. Pruebas automáticas (opcional, en la terminal)

Desde la carpeta del proyecto:

| Prueba | Comando o página | Resultado esperado |
|---|---|---|
| Motor Python | `.venv/bin/python -m pytest -q` | todos «passed» |
| Paridad JS ↔ Python | `web/tests/parity.html` | «PARIDAD OK» |
| Catálogo de gráficos | `web/tests/ui_catalog.html` | «CATALOGO OK» |
| Exportaciones | `web/tests/export_test.html` | «EXPORT OK» |
| Países (D-31) | `web/tests/countries_test.html` (borra y restaura Bolivia; con `?skipdelete=1` no la toca) | «PAISES OK» |
| Datos y calibración de Bolivia | `.venv/bin/python -m engine.tools.fetch_bolivia build --check` y `.venv/bin/python -m engine.tools.calibrate_bolivia --check` | «al día» |
| Rendimiento | `web/tests/perf.html` (en un navegador normal; tarda unos minutos) | «RENDIMIENTO OK»: cálculo < 16 ms por panel |
| Calibraciones | `.venv/bin/python -m engine.tools.extract_calibration --check` | «Calibraciones al día.» |

Las páginas de `web/tests/` se abren en el navegador con XAMPP en marcha. Tardan entre unos segundos y un par de minutos.

---

**Si algo no coincide,** anota el bloque y la casilla (por ejemplo, «T7, ka = 1 %»), el preset y una captura. Exportar los escenarios en JSON permite reproducir el caso exacto.
