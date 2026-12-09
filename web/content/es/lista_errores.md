# Lista exhaustiva de errores

Esta lista reúne en un solo lugar **todos los errores, erratas e incoherencias** detectados en el proyecto, sea cual sea su procedencia:

| Parte | Procedencia | Número |
|---|---|---|
| A | El paper de Tanner (2017) | 8 |
| B | Las hojas Excel del autor | 17 |
| C | Los datos y fuentes de Bolivia | 7 |
| D | Errores propios del desarrollo de la aplicación | 65 |
| E | Imprecisiones conocidas que se mantienen | 8 |

**Dónde se explica cada error con detalle:**
- **Partes A y B:** en las [Notas sobre el paper](notas.html), con explicación para el usuario, y en las [Decisiones de modelización](ayuda.html?doc=decisiones) (D-xx), con la decisión técnica.
- **Parte D:** en los [Errores y correcciones del desarrollo](ayuda.html?doc=desarrollo).

**Gravedad:**
- **Alta:** habría dado resultados numéricos incorrectos.
- **Media:** un supuesto, un dato o una documentación incorrectos.
- **Baja:** solo afectaba a los tests o a la presentación.

---

## A. Paper: Tanner (2017), IMF WP/17/123

| # | D-xx | Lugar | Error | Tratamiento en la aplicación | Gravedad |
|---|---|---|---|---|---|
| A1 | D-15 | Ec. (24), (28), (29) | El denominador de la IS abierta imprime $-im_{cyc}$; la derivación da $k=1-(1-\sigma_{cyc})(1-\tau)+im_{cyc}$ | Se usa $+im_{cyc}$. Con el signo impreso no se pueden reproducir a la vez las Fig. 4 y 6 | Alta |
| A2 | D-02 | Ec. (A3) | Escribe $(\varphi_{Ir}+\eta_{nx})$ | Se usa $(\varphi_{Ir}-\eta_{nx})$, como en (24); lo confirma la hoja ampliada (J101) | Alta |
| A3 | D-10 | Ec. (35) | El signo de la condición de Marshall-Lerner ampliada está invertido respecto a (34) | Se implementa «una relajación mejora la balanza» ⇔ $\eta_{nx}(b_{RRgap}/den+1)+im_{cyc}/den>0$ | Alta |
| A4 | D-16 | Ec. (A5b) | $\rho/\theta$ | Se usa $\rho\,\theta$ | Alta |
| A5 | D-18 | Nota 6, ec. (31) | El ejemplo cerrado del paper no cumple su propia condición de coherencia nominal; tampoco la calibración abierta (Δi/Δr^DISC = −0,35) | Aviso sin bloquear | Media |
| A6 | D-20 | Apéndice (A4)–(A6) | Con la calibración del paper ($\eta=0{,}7$), el suavizado de tasas da una dinámica oscilante y, con $\rho\approx0{,}7$, explosiva. El paper no lo comenta | Avisos `dynamic_oscillating` y `dynamic_unstable` | Media |
| A7 | D-05 | Fig. 4–6 | No se publica la calibración de corto plazo de la economía abierta | Reconstruida por ajuste a la Fig. 6 (error ≤ 0,05 p.p.) y marcada «reconstruido» | Media |
| A8 | D-03 | P. 17 y ec. (18) | El texto fija $\eta_{im}<0$, pero la ecuación no lo refleja: es ambiguo | Se sigue el texto, como hacen las hojas | Baja |

---

## B. Hojas Excel del autor

**Libros:**
- *CLOSED ECON* (FEB2017);
- *Small Model Fixed Exchange Rate*;
- *EXPANDED SIMPLE MODEL* (MAY2017): «Macronia».

| # | D-xx | Hoja y celda | Error | Tratamiento en la aplicación | Gravedad |
|---|---|---|---|---|---|
| B1 | D-06 | Tipo fijo, *Main Dashboard* | Con shocks de oferta o de inflación externa, el gap no cumple $Y=C+I+G+X-IM$ (error de 7,3e-3 con ss = 1 %; de 0,22 con $\pi^{EXT}_{gap}$ = 1 %) | Forma derivada de las ecuaciones estructurales; coincide en todos los escenarios publicados | Alta |
| B2 | D-19 | Ampliada, W40 | El componente de oferta omite la división por J95: con ss ≠ 0, el PIB no cuadra | Forma derivada | Alta |
| B3 | D-19 | Ampliada, W84 | El efp se suma íntegramente al spread de crédito; en el paper no ocurre | Parámetro `spread_efp`: 1 en Macronia y 0 en los demás | Media |
| B4 | D-13 | Ampliada, W115 | El shock de inversión se suma en niveles en la tabla, pero como % de Y^P en la descomposición | Siempre como % de Y^P | Media |
| B5 | D-17, D-11 | Abierta y ampliada | El empleo del sector no transable se fija a mano (L/1,03; L/1,2), incompatible con la igualación salarial (47b): un exportador gana 2,86 veces más (1,62 en Macronia) | Calibración coherente con salarios iguales, que reproduce el mismo Y^P y los mismos ratios; modo «Empleo fijo (como la hoja)» opcional | Media |
| B6 | D-12 | Abierta y ampliada | Fijan $c$ y obtienen $nx$ como residuo; el paper fija $z$ y obtiene $c$ | Equivalente; se sigue la hoja | Baja |
| B7 | D-07 | Abiertas, C5 | La celda «Sigma» actúa como α | Un único parámetro α (las dos celdas valen 0,3) | Baja |
| B8 | D-30 (a) | Ampliada, *External Sector*, J38 | La columna base resta una celda vacía (X155): solo ahí no se ajusta la tasa en USD por la inflación externa de los TT | Ajuste en todos los escenarios | Media |
| B9 | D-30 (b) | *External Sector*, J48/L48 | La deuda a corto plazo vuelve a sumar la variación de reservas: con intervención cambiaria, la balanza de pagos no cuadra | Se cuenta una vez | Alta |
| B10 | D-30 (c) | *External Sector*, J95 | «Reservas en meses de importaciones» divide por las exportaciones | Se usan las importaciones | Media |
| B11 | D-30 (d) | *Fiscal and CB*, L9 | En alt(i) el shock de impuestos se suma dos veces (en J9 y N9, una) | Se cuenta una vez | Alta |
| B12 | D-30 (e) | *Streamlined*, N132 | El «VaR al 10 %» usa NORMINV(1 − 0,909), es decir, el cuantil del 9,1 % | Cuantil del 10 % | Baja |
| B13 | D-30 (f) | *Streamlined*, R136–R138 | Falta el suelo en 0 del efp inducido (sí está en las otras columnas) | Suelo en todos los casos | Baja |
| B14 | D-30 (g) | *Streamlined*, N120–N122 | El «VaR conjunto» es un producto de cuantiles, que no es un cuantil de la distribución conjunta | No se reproduce | Media |
| B15 | D-30 (h) | *External Sector* L55; *Fiscal and CB* N42 | Valores pegados a mano: la intervención cambiaria de alt(i) (−1,427) y N42 = 23,19 | L55 se reproduce con el shock «Intervención cambiaria» | Baja |
| B16 | D-30 (i) | Ampliada, modos B y C; V158 | El modo B está marcado «DO NOT USE», el C usa valores pegados y V158 es un «model consistent fix» sin documentar | No se implementan | Baja |
| B17 | D-19, D-30 | Ampliada, W22, J125/J127 | El shock de cuenta de capital se convierte en efp con un coeficiente cuya derivación no se explica | Derivado: equivale a ΔNX = −ka sin variación de reservas; aviso si exige un efp > 10 p.p. | Baja |

---

## C. Datos y fuentes de Bolivia

| # | D-xx | Fuente | Problema | Tratamiento | Gravedad |
|---|---|---|---|---|---|
| C1 | D-24 | INE | Ya no publica a precios de 1990: usa el año de referencia 2017, y su serie trimestral solo empieza en 2017T1 | Serie anual del Banco Mundial (WDI, base 2017 desde 1960) como principal; coincide con el INE en 2017 (±0,2 %). Desde D-36, la trimestral se alarga hasta 1990 con el cuadro 01.01.01 del INE (base 1990), empalmado en 2017 como el WDI | Media |
| C2 | D-24 | INE | No se encontró publicada la retropolación a 1990 recomendada por el FMI; los cuadros por actividad hasta 2026T2 no tienen enlace directo | Pendiente | Media |
| C3 | D-24 | WDI | La hiperinflación de 1984–85 distorsiona el Kalman con Phillips (κ ≈ 4,8) | Inicio sugerido 1990, con aviso | Media |
| C4 | D-24, D-25 | BCB | No hay tasa de política tipo Taylor; la tasa pasiva no representa el coste del crédito | `i` = tasa activa; la pasiva va aparte | Media |
| C5 | D-24 | — | Las expectativas de inflación πᵉ no se observan | Expectativas adaptativas (π del año anterior), con aviso | Media |
| C6 | D-24 | WDI | El tipo de cambio S anterior a 1987 está en la unidad monetaria convertida (valores muy pequeños) | No se usa en los cálculos | Baja |
| C7 | D-14 | — | Rupturas de régimen cambiario (fijación en 2011, flotación desde el 29-jun-2026) que sesgan los filtros cerca de esas fechas | Rupturas marcadas en la vía C, con aviso | Media |

---

## D. Errores propios del desarrollo

Copiados del registro [Errores y correcciones del desarrollo](ayuda.html?doc=desarrollo). Cada uno se detectó y se corrigió durante el desarrollo; las pruebas automáticas impiden que vuelvan a aparecer.

| # | Etapa | Gravedad | Error o imprecisión | Cómo se detectó | Corrección |
|---|---|---|---|---|---|
| 1 | 1 | Alta | La reconstrucción de los parámetros de las Fig. 4–6 usaba el denominador de la IS tal como lo imprime el paper (−im_cyc). Salía im_cyc = 0, un ajuste espurio. | El ajuste no podía reproducir a la vez la Fig. 4 y la Fig. 6. | Se identificó la errata de signo (D-15) y se reajustó: η_im = −0,4, im_cyc = 0,3. |
| 2 | 1 | Baja | Un resumen en pantalla recortaba los estados a 4 caracteres: `excel_derived` aparecía como `excel`. | Revisión del resumen. | Solo afectaba a la presentación; el JSON era correcto. |
| 3 | 0 | Media | El primer `.htaccess` de la raíz bloqueaba todos los `.md` y `.json`, también los de `web/`, que la interfaz necesita. | Revisión de las reglas. | Se limitó a `CLAUDE.md` y `pytest.ini`. |
| 4 | 2 | Media | Se afirmó que la calibración abierta del paper cumplía la coherencia nominal (nota 6). No la cumple: Δi/Δr^DISC = −0,35. | Test de avisos. | Se corrigieron la documentación y el test (D-18). |
| 5 | 2 | Media | En D-18 se escribieron r = 1,42 % y π = 3,93 %; los valores correctos son 1,62 % y 3,73 %. | Nueva ejecución del cálculo. | Corregido en `decisions.md` y `erratas.md`. |
| 6 | 2 | Baja | El generador de parámetros aleatorios del test de identidades producía ratios de largo plazo que no sumaban 1. | El test de identidades falló. | Se corrigió el generador y se añadió el aviso `long_run_identity`. |
| 7 | 3 | Alta | Signo erróneo del término `spread_gap` en J98 (modelo ampliado). | El test que transcribe literalmente las fórmulas de la hoja. | Corregido a "−". |
| 8 | 3 | Media | Se supuso que la dinámica con ρ = 0,7 convergía con `paper_open`. Es explosiva: λ = −4,31. | Simulación. | Se añadieron los avisos `dynamic_unstable` y `dynamic_oscillating` (D-20); el test de convergencia pasó a usar Macronia. |
| 9 | 3 | Alta (seguridad) | El identificador de preset permitía rutas arbitrarias (`../`), y los mensajes de error mostraban rutas del servidor. | Revisión de seguridad. | Validación con expresión regular más lista blanca; tests de rutas maliciosas. |
| 10 | 5 | Alta | `CLAUDE.md` indicaba lanzar Python como `python -I -m engine.cli`, pero con `-I` Python no encuentra el paquete `engine`. | La primera prueba del puente PHP. | Se añadió `.venv/lib/python3.12/site-packages/model_viewer.pth` (documentado en `CLAUDE.md`). |
| 11 | 5 | Baja | El PHP de XAMPP (`serialize_precision` = 100) devolvía decimales de 50 dígitos. | Respuesta del endpoint. | `ini_set('serialize_precision', '-1')` en `_bridge.php`. |
| 12 | 5 | Media | Importar `statsmodels` tarda unos 4 s y ralentizaba todas las vías, aunque solo lo usa el Kalman. | Medición de tiempos (7 s por petición). | Importación solo bajo demanda: las vías A, B y C sin Kalman tardan ≈ 1,8 s. |
| 13 | 5 | Baja | Dos tests mal planteados: el cociente K/I estacionario es 1/(g+δ), no (1+g)/(g+δ); el índice de i_{t−1} de 2024T4 es −9, no −8. | Fallos de los propios tests (el motor era correcto). | Tests corregidos. |
| 14 | 5–6 | Media | Los datos sintéticos situaban el cambio a tipo flexible en 2025T4. La fecha real es el 29-jun-2026 (2026T3). | Búsqueda de fuentes en la etapa 6. | Generador, rupturas y textos corregidos (D-14). |
| 15 | 6 | Media | `CLAUDE.md` daba por hecho que el INE publica el PIB a precios de 1990. El INE ya publica con año de referencia 2017, y la serie trimestral solo empieza en 2017. | Descarga de los cuadros del INE. | Se usa como serie principal la del WDI (base 2017 desde 1960) y se documenta en D-24. |
| 16 | 6 | Media | El inventario permanente omitía el capital del último año (K de 2025, que se calcula con la FBKF de 2024). | Revisión de la salida. | Corregido; el test verifica la ecuación del inventario año a año. |
| 17 | 6 | Media | En la vía C, la función de producción fallaba si la ventana incluía años sin empleo (antes de 1991). | Primera ejecución con datos reales. | Usa el último tramo con datos completos y deja vacío el resto. |
| 18 | 6 | Media | Con datos desde 1960, la hiperinflación de 1984–85 distorsionaba el Kalman con Phillips (κ = 4,8). | Resultados con datos reales. | Cabecera `inicio_sugerido: 1990`, usada por defecto con aviso `suggested_start`. |
| 19 | 6 | Baja | El test de desestacionalización medía la "suavidad", y la caída de 2020 lo invalidaba. | El test falló. | Ahora mide la desaparición del patrón estacional, sin 2020–2021. |
| 20 | 6 | Media | En D-24 se tomó como `i` la tasa pasiva. Para el modelo (IS y r̄) es más pertinente la tasa activa, el coste del crédito. | Calibración del preset de Bolivia (etapa 7). | `i` = tasa activa e `i_pasiva` aparte (D-25). |
| 21 | 6 | Media | Sin dato de πᵉ, la vía B usaba π*, inadecuado en un país con expectativas ancladas al tipo fijo. | Validación del preset de Bolivia. | Expectativas adaptativas (π del año anterior), con aviso `pi_e_adaptive` (D-25). |
| 22 | 7 | Media | Primera versión de la calibración de Bolivia: como la pendiente de Phillips no era estimable, se recurrió a η = 0,7 del paper, que contradice la pendiente plana estimada. | Revisión del intervalo de confianza. | η = 5 (hoja Macronia), dentro del intervalo estimado (D-25). |
| 23 | 5–6 | Media | El Kalman permitía un ciclo AR(2) con raíz unitaria. En Bolivia el potencial no quedaba identificado: bandas de ±10²⁴ % y un Y^P (330 116) que entró en la mediana de la calibración. | Gráfico del gap con bandas en la interfaz (etapa 7). | Persistencia acotada en 0,95 (D-26); calibración regenerada (Y^P = 337 669). |
| 24 | 5 | Media | La vía C usaba α = 0,3 en la función de producción cuando la petición no traía α, aunque el conjunto de datos sugiere 0,489 y la interfaz mostraba ese valor. La tabla de la interfaz (336 678) no coincidía con la calibración (333 867). | Comparación de la tabla de la interfaz con `bolivia.json`. | α por defecto = `alpha_sugerido` de la cabecera; test `test_production_alpha_defaults_to_suggested`. |
| 25 | 5 | Media | El puente PHP medía el plazo de 90 s con `microtime` (reloj de pared). Un ajuste del reloj del sistema (un salto de 18 h durante una prueba) abortaba el cálculo con "superó el tiempo máximo". | Prueba de la interfaz: «Failed to fetch» en la vía C. | Reloj monotónico `hrtime()` en `_bridge.php`. |
| 26 | 5 | Baja | La etiqueta del Kalman decía "(con Phillips)" aunque se estimara sin Phillips, y el aviso sin Phillips atribuía siempre la ausencia a "falta de datos". | Revisión de la interfaz. | Etiqueta neutra; el aviso distingue la elección del usuario de la falta de datos. |
| 27 | 7 | Media | Errores de maquetación de la interfaz: la fila flexible del panel caía en el pie cuando no había controles; `1fr` sin `minmax(0, …)` impedía encoger las columnas; los `.katex-mathml` absolutos alargaban la página a 3 300 px; la leyenda tapaba el título del eje X; los títulos verticales de los mini-gráficos de la dinámica se solapaban. | Capturas con Chrome sin ventana. | Panel en flex por columnas, `minmax(0, 1fr)`, `position: relative` en los contenedores, leyenda anclada al contenedor y títulos encima de cada mini-gráfico. |
| 28 | 7 | Media | Las franjas de ruptura usaban la cadena "2012" como coordenada de un eje de categorías. Plotly la interpretaba como el índice 2012 y las series quedaban aplastadas a la izquierda. | Captura de la vía C. | Coordenadas por índice de categoría. |
| 29 | 7 | Baja | Si fallaba la primera petición de la lista de datos, el selector «Datos» quedaba vacío para siempre. | Captura de la vía C (fallo intermitente). | Hasta 3 reintentos, con un error visible. |
| 30 | 8 | Media | Con el preset Macronia, las 13 vistas de la economía cerrada y las del modo fijo no dibujaban nada: el motor rechaza las extensiones fuera del tipo flexible. | Recorrido automático del catálogo (`web/tests/ui_catalog.html`). | Las extensiones se toman como 0 en esos modos, con aviso (D-27). |
| 31 | 8 | Baja | El primer contraejemplo de la Fig. 7 apenas incumplía la condición (ΔNX = −0,001 p.p.) y no ilustraba nada. | Revisión visual. | Se exige al menos la mitad de la intensidad de la EML actual (D-28). |
| 32 | 8 | Baja | La descomposición del gap del modelo ampliado tiene 9 componentes y la paleta, 7 colores: el color se habría repetido. | Revisión del código. | Color fijo por componente, y se ocultan los que valen cero en todos los escenarios. |
| 33 | 8 | Baja | Se etiquetó la regla de Taylor de la economía cerrada como ec. (4); es la (10). | Comprobación con el texto del paper. | Corregido. |
| 34 | 9 | Media | En el primer borrador del texto del mapa EML se afirmaba que Bolivia cae en la zona en que una relajación empeora la balanza. Es falso: su EML vale +0,13, porque η_im = −0,4 (tomado del paper) garantiza el efecto precio. | Verificación numérica de cada afirmación cuantitativa de los textos. | Texto corregido; ahora explica que el resultado depende de η_im, que no se pudo estimar. |
| 35 | 9 | Baja | `explain.js` buscaba los textos con una ruta relativa a la página: fallaba desde `web/tests/`. | Prueba automática del catálogo. | Rutas relativas al propio módulo (`import.meta.url`). |
| 36 | 9 | Baja | El intérprete de Markdown no admitía cursiva dentro de negrita: aparecía «**Tanner…» en la página de notas. | Captura de `notas.html`. | Expresión regular de la negrita no codiciosa. |
| 37 | 9 | Baja | Con 3–4 paneles, los controles de dinámica, estado estacionario, PIB potencial y barrido restaban alto al gráfico; las trayectorias y la sensibilidad a ρ/φ_Icyc obligaban a desplazarse dentro del panel. | Revisión visual (capturas de `ui_smoke` 2, 3 y 8). | Controles plegables «⚙ Controles» superpuestos; cabecera compacta; mini-gráficos en 2 columnas y sensibilidad lado a lado cuando falta alto. |
| 38 | 10 | Baja | En el primer PDF, los símbolos «●» (valor modificado) y «⚠» no aparecían: Noto Sans no tiene esos glifos. | Revisión visual del informe. | Se toman de DejaVu Sans, como las fórmulas. |
| 39 | 10 | Baja | Las contribuciones nulas salían como «−0,000 %» en el PDF. | Revisión visual del informe. | `fmt_es` redondea antes de formatear. |
| 40 | 10 | Baja | El test de explicaciones del PDF no detectaba errores de marcado: `_para` recurre en silencio al texto plano. | Revisión del test. | El test sustituye `_para` por una versión estricta. |
| 41 | 11 | Baja | En `with_capital_account` se creaba el aviso con argumentos posicionales en otro orden (gravedad en el lugar de la referencia) y se importaba `Notice` de un módulo equivocado. | Primera ejecución de los tests. | Argumentos con nombre y la importación de `params`. |
| 42 | 11 | Media | Los saldos iniciales de las cuentas satélite se escribieron primero como ratios redondeados (p. ej. 0,0237). La réplica de la hoja se desviaba en 3e-10. | Comparación con los valores guardados del libro. | Ratios exactos derivados de las celdas; el extractor los genera y un test los compara. |
| 43 | 11 | Baja | En el test del VaR al 10 % se leyó «0,909» como el cuantil 0,0909; la hoja calcula NORMINV(1 − 0,909). | El test no reproducía N143. | Corregida la lectura de la fórmula. |
| 44 | 11 | Baja | `\$` dentro de las fórmulas de las explicaciones rompía KaTeX. | `web/tests/ui_catalog.html`. | Superíndice «USD» en lugar del símbolo. |
| 45 | 11 | Media | Con la calibración de Bolivia, un flujo de capitales del 2 % del PIB generaba un efp del 50 % sin ningún aviso. | Captura de prueba (`ui_smoke` caso 10). | Aviso `ka_large_efp` en los dos motores (D-30). |
| 46 | 11 | Baja | Las tablas de los gráficos de cuentas desbordaban en horizontal con 4 paneles, y las etiquetas inclinadas de la balanza de pagos tapaban el gráfico. | Capturas (`ui_smoke` caso 9). | Solo los valores sin salto de línea; etiquetas cortas con el nombre completo en el texto emergente. |
| 47 | 12 | Baja | La primera prueba de rendimiento daba 0,0 ms en todos los gráficos: con `--virtual-time-budget`, el reloj del Chrome sin ventana no avanza durante la ejecución. | Resultado imposible (0 ms para dibujar con Plotly). | `perf.html` se ejecuta en tiempo real y envía el resultado en una petición que se lee del registro de Apache. |
| 48 | 12 | Baja | El primer borrador del manual de test pedía ver «q < 100» con ka = 1 % en Macronia (q = 99,96 se muestra como 100,0) y no decía que hay que activar Alt. 1, que el preset trae desactivado. | Comprobación de cada valor del manual con el motor. | Se indica activar Alt. 1 y comprobar q en % de desviación (−0,04 %). |
| 49 | 12 | Media | El mapa EML resolvía 1 681 equilibrios en cada redibujado, incluso al mover un shock, del que no depende: era 30 veces más lento que la mediana de los gráficos. | `web/tests/perf.html` (cálculo separado del dibujo). | Rejilla 31×31 y caché mientras no cambien los parámetros. |
| 50 | 12 | Baja | En `manual.md`, una cursiva al final de una negrita (`***`) rompía el conversor a PDF. | `tests/test_export.py::test_all_explanations_convert`. | Negrita y cursiva separadas. |
| 51 | 12 | Alta | El puente PHP → Python solo funcionaba en Linux: buscaba `.venv/bin/python`, esperaba la salida con `stream_select` (no funciona con tuberías en Windows) y no pasaba `SYSTEMROOT`, sin la que Python no arranca en Windows. | Redacción de `instalacion.md` (instalación en Windows). | Rama `mv_run_python_windows` en `_bridge.php`: `.venv\Scripts\python.exe`, salida a ficheros temporales del sistema que se borran al terminar, espera con `proc_get_status`. Pendiente de probar en un Windows real. |
| 52 | 13 | Baja | El test de limpieza de borradores caducados fallaba: `create_staging` ya borra los de más de 24 h antes de crear uno nuevo, así que el borrador «viejo» del test desaparecía antes de comprobarlo. | Primera ejecución de `tests/test_countries.py`. | El test comprueba la limpieza a través de `create_staging`. |
| 53 | 13 | Baja | El test del validador esperaba el aviso de Marshall-Lerner con el preset `paper_closed`, que está en modo cerrado y no tiene sector externo. | Primera ejecución de `tests/test_validate.py`. | Se comprueba el aviso de coherencia nominal. |
| 54 | 13 | Baja | La lectura de la PWT 11.0 fallaba con las filas sin año o sin código de país. | Primera extracción de la PWT de todos los países. | Esas filas se ignoran. |
| 55 | 13 | Media | Leer el xlsx de la PWT 11.0 costaba ≈ 20 s por país: la descarga de un país por la web rozaba el plazo del puente. | Medición de la descarga de Perú. | Extracto compacto en JSON (`storage/cache/pwt/pwt110_paises.json`): 5 s por país, 32 s la primera vez. Para Bolivia da lo mismo que el xlsx (test). |
| 56 | 13 | Baja | El test que restaura Bolivia con `fetch_bolivia build` no regeneraba su `calibration.json` y daba por perdido el preset. | Primera ejecución de los tests de la etapa 13.4. | El test llama también a `calibrate_saved`. |
| 57 | 13 | Baja | En la prueba de la interfaz de países, el plazo de 20 s para el aviso «No hay ningún país cargado» era corto: con `--virtual-time-budget`, la recarga y el cálculo de la sección 5 tardan más. | Primera ejecución de `web/tests/countries_test.html`. | Plazo de 90 s. |
| 58 | 13 | Media | Al guardar un paquete, `sync_header` añadía «alpha_sugerido» y «kalman_phillips» también a la cabecera de `trimestral.csv`, que no tiene K ni π. Bolivia exportada y reimportada dejaba de coincidir con su copia congelada, y `fetch_bolivia build --check` habría fallado. | Comparación byte a byte tras `countries_test.html`. | Esas dos claves solo se añaden a la serie anual. Test de ida y vuelta byte a byte (`test_export_and_reimport_package`). |
| 59 | 13 | Media | Al guardar o borrar un país, la página guardaba el estado con el preset nuevo (p. ej. `country_zzt`) antes de recargarse. Si el navegador redibujaba antes de recargar, la barra lateral buscaba un preset que esa página aún no tenía y fallaba (error de JavaScript intermitente). | `web/tests/countries_test.html`, que ahora anota fichero, línea y traza de cada error. | `store.saveForReload`: guarda en localStorage sin redibujar y sin que un guardado pendiente lo pise. |
| 60 | 13 | Baja | `web/tests/ui_catalog.html` esperaba 1,5 s fijos a que arrancara la aplicación: con el servidor cargado fallaba a veces. | Ejecución seguida de todas las pruebas. | Espera a que la aplicación esté lista (hasta 30 s). |
| 61 | 14 | Media | En el asistente de países, el resultado de «Comprobar con una calibración de prueba» no se mostraba: `call()` redibuja en su `finally`, antes de que el manejador guarde la respuesta, y nadie volvía a dibujar. El fallo existía desde la etapa 13.6, pero la prueba de entonces no pulsaba ese botón. | `web/tests/countries_test.html` ampliada en la etapa 14.3 (tabla de r̄), con registro de los errores de la API y de las promesas. | Se redibuja después de guardar la respuesta. La prueba comprueba ahora la calibración de prueba y la tabla de r̄. |
| 62 | 15 | Media | En la vía C, con la serie con proyecciones del FMI (`anual_con_proyecciones`), los años 2026–2031 no se distinguían de los observados en los gráficos, y la tabla y «Usar este Y^P» tomaban el último año con potencial, que era proyectado: el HP de Bolivia copiaba a los modelos su Y^P de 2031 (331 997) en lugar del de 2025 (328 344). La función de producción sí se quedaba en 2025, porque no tiene K ni L proyectados. | Pregunta del usuario sobre cuántos años predice el cálculo del PIB potencial (8-dic-2026). | D-34: la API marca los periodos con `Y_proyeccion = 1` (`projected`, `last_observed`) y el «último» Y^P es el del último periodo observado; los gráficos sombrean la proyección y la tabla lo explica, con el Y^P final de la proyección solo como información. Test: `test_route_c_marks_projections_and_uses_last_observed`. |
| 63 | 16 | Baja | El aviso de estacionalidad (D-33) no saltaba con el PIB nominal trimestral del INE de 1990–2024 sin desestacionalizar: el umbral R² ≥ 0,25 se fijó con la serie corta de Bolivia (2017–2025), y en una serie larga el ruido (la inflación de los años noventa) deja el R² en 0,17 aunque la prueba F dé p ≈ 1e-5. | Etapa 16.2, al probar el importador con los cuadros reales del INE. | Criterio adicional para series de 40 o más variaciones: R² ≥ 0,10 y p < 0,001 (`validate.is_seasonal`). La serie ajustada de Bolivia sigue sin avisar. Test: `test_seasonality_long_series_criterion`. |
| 64 | 16 | Media | El importador (D-35) proponía «variación interanual del índice» para una columna «Inflación interanual (%)» si el título de la tabla decía «Índice de precios al consumidor»: el contexto de la tabla (índice) pesaba más que el nombre de la columna, y la inflación se habría calculado sobre una tasa. | Etapa 16.5, al preparar el manual de test con un CSV mensual del IPC. | Si el nombre de la columna la declara tasa («(%)», «variación», «interanual», «inflación», «tasa»…), no se trata como índice: escala 0,01 y sin transformación. Test: `test_proposal_rate_column_under_index_title`. |
| 65 | 16 | Media | El empalme del importador (D-35) reescalaba lo importado con la mediana del cociente de todo el solapamiento. Con dos bases que crecen distinto (Bolivia, base 1990 frente a base 2017: el cociente baja un 5 % entre 2017 y 2024) dejaba un salto de nivel de un 2 % en la unión y alteraba el crecimiento de ese año. | 9-dic-2026, al analizar el cuadro 01.01.01 del INE (base 1990) que bajó el usuario. | El factor es el cociente de las sumas del primer año común (el último para los periodos posteriores), como hacen el INE y el Banco Mundial (`merge.splice_factors`). La vista previa lo muestra. Test: `test_fill_y_backwards_and_modes`. |

---

## E. Imprecisiones conocidas que se mantienen

- **Parámetros de corto plazo de `paper_open`:** están reconstruidos, con un error máximo de ≈ 0,05 p.p. frente a las figuras (D-05).
- **Vía B para Bolivia:** es poco fiable; se recomienda la vía C (D-25).
- **Estado estacionario de Bolivia:** ψ = 0,241 en el modelo frente a 0,198 en los datos (D-25).
- **Fuentes de Bolivia pendientes:** los cuadros trimestrales por actividad del INE hasta 2026T2 y las series mensuales del BCB y del IPC (D-24).
- **Tipo de cambio `S` anterior a 1987:** está en la unidad monetaria convertida por el WDI (valores muy pequeños); no se usa en los cálculos.
- **Cuentas satélite de Bolivia:** solo el tipo de cambio anterior (12,5 Bs/USD) es de Bolivia; los saldos iniciales son los de Macronia (D-30).
- **Puente PHP → Python en Windows:** escrito pero no probado en un Windows real (error 51).
- **Calibración automática de otros países (D-31, D-32):** se avisa, sin bloquear, cuando r̄ sale fuera de [−2 %, 8 %], cuando la ψ del modelo se aleja más de un 50 % de la observada y cuando 4 o más parámetros de corto plazo vienen del paper. Desde D-32, r̄ sale por defecto de la tasa de política (Perú: 0,6 %, en vez del 14,2 % de la activa). Ninguna tasa de mercado cuadra a la vez la regla de Taylor y la inversión de largo plazo: la activa da una ψ demasiado baja y la de política, demasiado alta. La tabla «Tasa para r̄» muestra el descuadre y ofrece la tasa implícita. Conviene revisar esos valores con los deslizadores.

---

**Cómo se mantiene esta lista.** Cada nuevo error se añade a su fichero de origen y también aquí:
- erratas del paper o de las hojas: `docs/decisions.md` y «Notas sobre el paper»;
- errores del desarrollo: `docs/errores_y_correcciones.md`.
