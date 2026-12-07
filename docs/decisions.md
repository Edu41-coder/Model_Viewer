# Decisiones de modelización

Registro de las decisiones tomadas al pasar el paper y las hojas Excel a código.
Cada una tiene un identificador `D-xx`, que se cita en el código y en los tests.
Regla general (decisión del usuario): ante una discrepancia, **se sigue el cuerpo principal del paper** y se documenta aquí.

---

### D-01 · Fuente de verdad
Las ecuaciones salen del paper (Tanner 2017, IMF WP/17/123). Las hojas Excel sirven para la **calibración** y como **referencia numérica**. Si una hoja contradice al paper o es internamente incoherente, prevalece el paper o la derivación coherente, y la discrepancia se anota aquí.

### D-02 · Errata de signo en (A3)
(A3) escribe $(\varphi_{Ir} + \eta_{nx})$, mientras que (24) y (29) escriben $(\varphi_{Ir} - \eta_{nx})$.
**Se usa $(\varphi_{Ir} - \eta_{nx})$.** Lo confirma la hoja ampliada: `J101 = φ_Cr + φ_Ir − η_nx`.

### D-03 · Convención de signo de $\eta_{im}$
El texto (p. 17) fija $\eta_{im} < 0$ y la ec. (18) es $IM = Y^P[im + im_{cyc}\,gap + \eta_{im}\,rpim]$.
**Se aplica literalmente.** Por tanto $\eta_{nx} = \eta_x - \eta_{im} > 0$, y la condición de Marshall-Lerner en sentido estrecho es $\eta_x - \eta_{im} > 0$. Las tres hojas usan esta convención.

### D-04 · Tipo de cambio real
$q_t = r^{EXT}_t + rp_t - r_t + \bar q$, con $\bar q = 0$, es decir, $q = efp + \bar r - r$. Si $q$ sube, el tipo de cambio se deprecia. Índice mostrado: $100\,(1+q)$.
Términos de intercambio: $\ln TT = \ln P^X - \ln P^{IM}$, ambos como desviaciones logarítmicas respecto a su base.

### D-05 · Calibración de corto plazo de `paper_open` (reconstruida)
Ninguna hoja contiene la calibración exacta de las Fig. 4–6. Por eso:
- **Largo plazo:** se toma del libro *Fixed Exchange Rate*, que reproduce exactamente la columna base de la Fig. 6 (GDP 18.33; C 11.92; I 3.34; G 2.75; X 1.45; IM 1.12).
- **$\beta_\pi$, $\beta_{gap}$, $\eta$:** se toman del libro cerrado (1.5, 0.5 y 0.7).
- **$\sigma_{cyc}$, $\varphi_{Ir}$, $\nu$:** del libro *Fixed* (0.7, −0.6 y 0.03).
- **$\eta_x$, $\eta_{im}$, $im_{cyc}$, $\theta$:** se **reconstruyen** con una búsqueda en rejilla de valores redondos, usando la IS con el signo correcto de $im_{cyc}$ (D-15). El criterio es minimizar el error máximo frente a 20 cifras publicadas de la Fig. 6 (alt(i) y alt(ii)). Resultado: **$\eta_x=0.4$, $\eta_{im}=-0.4$, $im_{cyc}=0.3$, $\theta=0.1$**.
  - El error máximo es ≈ 0.05 p.p., dentro del redondeo de la figura. La identidad $Y=C+I+G+X-IM$ se cumple de forma exacta.
  - Reproduce además los componentes de la Fig. 4 al redondear a dos decimales: TT −0.548 % → −0.55 %; efp −0.976 % → −0.98 %. Así descarta a la segunda mejor combinación ($\eta_{im}=-0.3$, $im_{cyc}=0.4$, que daría −0.56 %).
  - $\eta_x$ queda identificado por la identidad de las exportaciones: $X/Y^P = x + \eta_x(q + (1-\nu)\ln TT)$ ⇒ $\eta_x \approx 0.41$.
  - Un ajuste previo con el signo impreso del paper daba $im_{cyc}=0$, que es incompatible con el texto. Ese resultado se descarta.
  - La interfaz marca estos cuatro valores como "reconstruidos".

### D-06 · Modo de tipo de cambio fijo: incoherencia de la hoja
Con un shock de oferta (`ss`) o de inflación externa (`pi_ext_gap`) no nulo, las fórmulas cerradas del gap de la hoja *Main Dashboard* **no cumplen la identidad** $Y = C+I+G+X-IM$. El error es de 7.3e-3 con ss = 1 % y de 0.22 con `pi_ext_gap` = 1 %; se comprobó numéricamente. Con los shocks fiscal, efp y TT la hoja sí es coherente.

**Se usa la forma derivada de las ecuaciones estructurales.** Con un tipo nominal fijo:
- paridad de intereses: $i = \bar r + \bar\pi^{EXT} + \pi^{EXT}_{gap} + efp$;
- curva de Phillips anclada en la inflación externa: $\pi = \bar\pi^{EXT} + \pi^{EXT}_{gap} + \tfrac{1}{\eta}(gap-ss) + \theta\,efp$;
- tipo de cambio real: $q = (\bar\pi^{EXT}+\pi^{EXT}_{gap}) - \pi$.

Las expresiones completas están en `docs/model_spec.md` §3. La forma derivada coincide con la hoja en todos sus escenarios publicados, que solo usan gp, tp, efp y TT. La hoja no incluye $\theta$ (vale 0); aquí se incluye por generalidad.

### D-07 · Etiqueta "Sigma" en las hojas
En las hojas abiertas, la celda `C5` ("Sigma" = 0.3) actúa como $\alpha$ en los exponentes de estado estacionario, y `C11` ("Capital share" = 0.3) como $\alpha$ en el resto. **Se usa un único parámetro `alpha`.** Los tests detectarían cualquier diferencia, porque ambas celdas valen 0.3 en todas las hojas.

### D-08 · Unidades internas
Internamente todo se expresa en **fracciones decimales** (0.02 = 2 %), y los niveles en las unidades de $Y^P$. Las conversiones (%, puntos básicos, unidades monetarias, índice base 100) existen solo en la capa de presentación.

### D-09 · Restricciones: avisar sin bloquear (decisión del usuario)
Las condiciones se evalúan y se muestran como avisos, sin impedir el cálculo:
- $den<0$;
- $\varphi_{Ir}-\eta_{nx}<0$;
- coherencia de la tasa real y nominal (nota 6, ec. 31);
- condición EML;
- $0<\sigma_{cyc}<1$;
- $|\eta_{nx}/(\varphi_{Ir}-\eta_{nx})|<1$.

### D-10 · Signo de la condición EML (35)
Con (32) y (33), el efecto de una relajación de una unidad ($r^{DISC}=-1$) sobre la balanza es:
$$\frac{\Delta nx}{-r^{DISC}} = (\eta_x-\eta_{im})\left[\frac{b_{RRgap}}{den}+1\right] + \frac{im_{cyc}}{den}.$$
La ec. (35) impresa tiene el signo global invertido respecto a su propia ec. (34). **Se implementa la condición "una relajación mejora la balanza" como la expresión anterior > 0**, que es lo que el texto describe. El efecto precio es positivo; el efecto renta es $im_{cyc}/den < 0$.

### D-11 · Empleo sectorial en estado estacionario
- **Paper (47b–c):** la igualación salarial determina $L_N/L_X = (P_X A_X/A_N)^{-1/\alpha}$.
- **Hojas:** fijan $L_N = L/1.03$ (abierta) o $L/1.2$ (Macronia), lo que es incompatible con (47b) cuando $A_N = A_X$ y $P_X = 1$.

**La sección "Estado estacionario" ofrece dos modos:** "L_N exógeno (hojas)", por defecto para reproducirlas, e "igualación salarial (ec. 47)".

### D-12 · Parametrización de los ratios de largo plazo
- **Paper (52):** fija $z$ y obtiene el consumo como residuo, $c = 1-\psi-\gamma+z$.
- **Hojas:** fijan $c$ (0.65) y obtienen $nx$ como residuo.

Son equivalentes. **Se sigue la hoja** ($c$ dado, $nx = 1-c-\psi-\gamma$, $im = x - nx$), y se muestra $z=-nx$.

### D-13 · Modelo ampliado (Macronia)
La hoja ampliada añade al paper:
- spread de crédito $sp = sp_0 + sp_{gap}\,gap + sp_r (r-\bar r) + efp$;
- consumo sensible a la tasa de crédito ($\varphi_{Cr}$);
- gasto público cíclico ($g_{cyc}$);
- tasa impositiva cíclica distinta ($\tau_{cyc}$);
- acelerador ($\varphi_{Icyc}$);
- shock de cuenta de capital;
- balanza de pagos.

Se implementa en la Etapa 3 (sección "Dinámica"), validando contra las celdas de la hoja. El suavizado $\rho$ de (A4) **no** está en la hoja: se implementa según (A4)–(A6), con $\rho=0$ por defecto.
Discrepancia menor detectada: la hoja suma el shock de inversión `dd_i` en niveles (`W115 = Y^P·(…) + W6`), pero lo trata como % en la descomposición. **Se trata como % de $Y^P$.**

### D-14 · Bolivia: régimen cambiario (información del usuario, dic. 2026)
Hoy el régimen es **flexible**, con un tipo de entre 12 y 13 Bs/USD, y se modela con el modo flexible. La intervención del BCB se representa con $\beta_{efp}$ (coeficiente de efp en (25); vale 1 en el paper).
El nivel nominal (`S_nominal` = 12.5, editable) solo sirve para convertir unidades. Para 2011–2025 (tipo fijo de 6.96) se usa el modo fijo.
En las series históricas, el cambio de régimen se marca como ruptura estructural.
**Fechas confirmadas (etapa 6):**
- tipo fijo a 6,96 Bs/USD desde noviembre de 2011;
- **régimen flexible desde el 29 de junio de 2026** (Resolución Ministerial 245/2026 y Resolución de Directorio del BCB 88/2026; primer tipo oficial: 9,73 Bs/USD; el BCB calcula el tipo diario con las operaciones del sistema financiero).

Rupturas en los datos: `2011Q4, 2026Q3` (trimestral) y `2012, 2026` (anual). El periodo fijo es, por tanto, 2011–2026T2.

### D-15 · Errata de signo de $im_{cyc}$ en (24), (28) y (29)
El paper imprime el denominador de la IS abierta como $\{1-[(1-\sigma_{cyc})(1-\tau)+im_{cyc}]\}$. Derivando desde (15), (6b), (7), (3), (16') y (18'), las importaciones restan demanda ($-im_{cyc}\,gap$), así que el término correcto es
$$k = 1-(1-\sigma_{cyc})(1-\tau)+im_{cyc}.$$
Las hojas usan este signo: en *Fixed*, `J86` contiene `1-(L8-F32-…)`; en la ampliada, `J98` contiene `…-F32`. **Se usa $k$ con $+im_{cyc}$.** Con el signo impreso no se cumpliría la identidad $Y=C+I+G+X-IM$ cuando $im_{cyc}\neq 0$.

### D-16 · Errata en (A5b): $\rho/\theta$ → $\rho\,\theta$
De (A5a), $r_t = \rho i_{t-1} + (1-\rho)[\bar r + b_{RR\pi}(\pi^e-\pi^*) + b_{RRgap}gap - b_{RRss}ss + b_{RRefp}efp] - \rho\,\pi_t + r^{DISC}$, con $\pi_t=\pi^e+\frac1\eta(gap-ss)+\theta\,efp$.
Por tanto $\tilde b_{RRefp}=(1-\rho)b_{RRefp}-\rho\theta$. Los demás coeficientes tilde de (A5b) coinciden con esta derivación. **Se usa $-\rho\theta$.** Se verificará numéricamente en la Etapa 3 (simulación dinámica frente a la recursión explícita).

### D-17 · Calibración de largo plazo coherente con la igualación salarial (aprobada por el usuario)
**Problema (amplía D-11).** Las hojas abiertas suponen $A_N=A_X$ y $P_X=1$, pero asignan el empleo exógenamente ($L_N=L/1.03$ o $L/1.2$). Con esa asignación, el valor del producto marginal del trabajo exportador es **2.86 veces** el del no transable en la hoja *Fixed* y la de las Fig. 4–6, y **1.62 veces** en Macronia. Esto viola (47a). Imponer (47) con las productividades de la hoja daría $L_N=L_X$ y $x\approx 50\,\%$, incompatible con el $x=7.9\,\%$ publicado.

**Solución.** Con Cobb-Douglas, capital compartido y salarios iguales, la participación de cada sector en el valor del producto es igual a su participación en el empleo: $x = L_X/L$. Se calibra:
1. $L_N = (1-x)\,L$;
2. $P_XA_X/A_N = (L_N/L_X)^{-\alpha}$ por (47b);
3. $A_N$ escalado para que $Y^{SS}=Y^P$. Como $Y\propto A_N^{1/(1-\alpha)}$ con el cociente fijo, el escalado es exacto.

$K/Y=\alpha(1-\tau)/(\bar r+\delta)$ no depende de la tecnología, así que **$Y^P$, $x$, $\psi$ y $K/Y$ no cambian**, y los resultados de corto plazo y las figuras del paper quedan idénticos.

| Preset | $A_N$ | $A_X$ | $L_N/L$ | Salario X/N (hoja → coherente) |
|---|---|---|---|---|
| `paper_open`, `fixed_er` | 0.15 → 0.15565 | 0.15 → 0.07453 | 97.1 % → 92.1 % | 2.86 → 1.00 |
| `macronia_expanded` | 9.5526 → 10.2340 | 9.5526 → 7.2990 | 83.3 % → 75.5 % | 1.62 → 1.00 |

**Implementación.**
- `engine/model/steady_state.py::coherent_labor_calibration`, aplicada por el extractor.
- Los presets guardan los valores coherentes en `params` (estado `coherent`), los originales en `sheet_long_run` (estado `excel`) y `labor_mode = "wage_equalization"`.
- La sección "Estado estacionario" ofrece:
  - "Igualación salarial (ec. 47)", por defecto: $L_N$ es endógeno, y al mover $P_X$ o $A_X$ el empleo se reasigna entre sectores, lo que permite estudiar la enfermedad holandesa;
  - "Empleo fijo (como la hoja)": reproduce el Excel.

**Tests.** `tests/test_calibration.py::test_coherent_labor_calibration` y `::test_sheet_long_run_reproduces_sheet`.

### D-18 · El ejemplo cerrado del paper no cumple su propia coherencia nominal (nota 6)
El paper (p. 12) dice que los coeficientes de su ejemplo son "coherentes": $r^{DISC}$, la tasa nominal y la tasa real se mueven en la misma dirección. Con su calibración ($\beta_\pi=1.5$, $\beta_{gap}=0.5$, $\eta=0.7$, $den=-2.456$):
- la condición real se cumple: $b_{RRgap}/den+1 = 0.506>0$;
- la condición nominal **no**: $\frac{\beta_\pi}{\eta\,den}+\frac{\beta_{gap}}{den}+1=-0.076<0$.

La hoja de Tanner lo confirma. En alt(ii), con $r^{DISC}=-1\%$, la tasa nominal **sube** de 6.79 % a 6.87 %, porque la inflación sube (3.97 % → 4.55 %) más de lo que baja la tasa real (2.82 % → 2.32 %).

**No se corrige nada**, porque el modelo es correcto. La afirmación del texto es inexacta. El aviso `coherence_nominal` aparece con los presets `paper_closed` y `paper_open`, y es el comportamiento esperado. La calibración abierta (Fig. 4–6) tampoco cumple la condición: $\Delta i/\Delta r^{DISC}=-0.35$. Con $r^{DISC}=-1\%$, la tasa real baja de 2.00 % a 1.62 %, la inflación sube de 3.00 % a 3.73 % y la nominal sube de 5.00 % a 5.35 %. El preset `fixed_er` no tiene regla de Taylor, así que la condición no aplica.
Tests: `tests/test_paper_figures.py::test_base_scenarios_notices` y `::test_d18_…`.

### D-19 · Modelo ampliado (hoja Macronia): spread frente a efp, shock de oferta y cuenta de capital
**Implementación.** `engine/model/expanded.py` replica la hoja *OPTIONAL FULL MODEL APPENDIX*. Lo verifica `tests/test_expanded.py`, que transcribe literalmente las fórmulas J95–J106 y W35–W119 y las compara con el motor bajo 200 combinaciones de shocks aleatorios no nulos. La hoja solo publica escenarios con shocks nulos.

1. **efp en el spread.** La hoja suma $efp$ íntegramente al spread de crédito (`W84 = … + W19`). Con eso el modelo ampliado **no** contiene al del paper, donde $efp$ no afecta a la tasa de crédito. Se añade el parámetro `spread_efp`: vale 1 en `macronia_expanded` (estado `sheet_formula`) y 0 en los demás presets. Con todas las extensiones a 0, el motor ampliado coincide con el del paper (test `test_paper_model_is_special_case`). Por eso el modo flexible usa el motor del paper cuando no hay extensiones activas y el ampliado cuando las hay.
2. **Shock de oferta.** `W40 = (1+K71)·K64·W12` omite la división por `J95`. Es el mismo tipo de error que en la hoja de tipo fijo (D-06). Con $ss\neq0$ la hoja incumple $Y=C+I+G+X-IM$. **Se usa la forma derivada**, $-(1+sp_r)\,\tilde b_{RRss}\,ss/J95$.
3. **Shock de cuenta de capital** (`W22`, "Financial account flows"). La hoja lo convierte en $efp$ con un coeficiente compuesto (`J127 = 1/J125`) cuya derivación no está en el paper. **Implementado en la etapa 11: ver D-30.**
4. **Balanza de pagos, deuda externa y fiscal y métricas de "valor en riesgo"** (*Streamlined Dashboard*, filas 77–158; hojas *External Sector* y *Fiscal and CB Dashboard*). **Implementados en la etapa 11: ver D-30.**

### D-20 · Estabilidad de la dinámica con suavizado de tasas
Con suavizado, la tasa nominal sigue $i_t - i^* = \lambda\,(i_{t-1}-i^*) + (\text{shocks})$, donde
$$\lambda = \rho\cdot\frac{\partial i}{\partial r^{DISC}} = \rho\left(\tilde b_{RRgap}\frac{1+sp_r}{J95}+1+\frac{1+sp_r}{\eta\,J95}\right),$$
porque el término de suavizado $\rho(i_{t-1}-\pi^e-\bar r)$ entra en la RR exactamente igual que $r^{DISC}$.
- Si $\partial i/\partial r^{DISC}<0$ (la incoherencia nominal de D-18), entonces $\lambda<0$ y la trayectoria **oscila**.
- Si $|\lambda|\ge1$, es **explosiva**.

| Calibración | ρ = 0.3 | 0.5 | 0.7 | 0.9 |
|---|---|---|---|---|
| `paper_open` (η = 0.7) | −0.18 | −0.53 | **−4.31** | **1.47** |
| `paper_open` con η = 2 | 0.07 | 0.14 | 0.28 | 0.60 |
| `macronia_expanded` (η = 5) | 0.03 | 0.06 | 0.13 | 0.37 |

**Se avisa sin bloquear** (D-09): `dynamic_oscillating` (información) y `dynamic_unstable` (advertencia). λ se devuelve en `coeffs.lambda`.
Tests: `tests/test_stage3.py::test_dynamic_root_lambda_d20`, que verifica en una simulación que $i_t-i^*=\lambda(i_{t-1}-i^*)$.

### D-21 · PIB potencial: inversión del modelo (vía B) y nivel anual de Y^P
**Vía B.** El gap se despeja por tres ecuaciones con los datos observados de un solo periodo (`engine/potential/inversion.py`):
- **Phillips (26):** $gap=\eta(\pi-\pi^e-\theta\,efp)+ss$. En la economía cerrada $\theta=0$; con tipo de cambio fijo, el ancla es $\pi^{EXT}$ (D-06).
- **Taylor (25):** con suavizado se usa $i=\rho\,i_{t-1}+(1-\rho)[\ldots]+r^{DISC}$, coherente con (A5b) y D-16. Con tipo de cambio fijo no hay regla de Taylor, así que esta vía se omite y se explica por qué.
- **IS (24):** se usa $r=i-\pi$ observado en $C+I+G+NX=gap$, con las formas del modelo ampliado si hay extensiones (D-13). Con tipo de cambio fijo, $q=\pi^{EXT}-\pi$.

Si los datos los genera el propio modelo, las tres vías recuperan exactamente el gap y el Y^P en los cuatro presets (`tests/test_potential.py::test_inversion_recovers_model_potential`). La dispersión entre ellas es, por tanto, un diagnóstico de la calibración:
- más de 2 p.p.: advertencia;
- entre 0,5 y 2 p.p.: información.

Se propone la **mediana** de las tres estimaciones.

**Nivel anual.** Los modelos trabajan con flujos anuales. Por eso, el Y^P que el botón "Usar este Y^P en los modelos" copia (`to_params.Y_P`) es el **anual**: con datos trimestrales, el potencial del periodo × 4.

### D-22 · PIB potencial: filtro de Kalman con curva de Phillips (vía C)
El modelo de componentes no observados es:
- $y=y^*+c$;
- $y^*_t=y^*_{t-1}+g_{t-1}+\varepsilon^*$ y $g_t=g_{t-1}+\varepsilon^g$;
- $c$ es un AR(2) estacionario (parametrizado por sus autocorrelaciones parciales);
- $\pi-\pi^e=\kappa c+\varepsilon^\pi$.

Se estima por máxima verosimilitud con `statsmodels`, con inicialización difusa para $(y^*,g)$ y estacionaria para el ciclo.

**$\sigma_g$ no se estima:** se fija en $\sigma_c/\sqrt{\lambda}$, con $\lambda$ igual que en el HP (1600 trimestral, 100 anual). Su estimación libre suele acabar en cero ("pile-up"). Es la forma habitual de anclar la suavidad del crecimiento potencial.

Si falta $\pi^e$, se usa la inflación del periodo anterior. Sin serie de inflación, el modelo se estima sin Phillips (aviso `kalman_no_phillips`).

Se devuelven el potencial **suavizado** (dos colas), el **filtrado** (en tiempo real) y una banda del 95 % para el gap.

En la serie sintética recupera κ = 0,33 (verdad: 0,30) y el gap con una correlación de 0,98. El HP y la función de producción alcanzan ≈ 0,78 (`tests/test_potential.py::test_route_c_synthetic_accuracy`).

### D-23 · PIB potencial: función de producción, rupturas y datos sintéticos
- **Función de producción.** Cobb-Douglas con la misma tecnología que (36). La PTF es el residuo de Solow, y su tendencia y el empleo potencial salen del HP con el mismo λ (o de una serie `L_pot` si se aporta). El capital se toma tal cual. Si falta, se construye por inventario permanente a partir de la inversión: $K_0=I_0/(g_I+\delta)$ (Harberger) y δ trimestral $=1-(1-\delta)^{1/4}$.
- **Rupturas (D-14).** Las fechas vienen de la cabecera del CSV (`# rupturas:`) o de la petición.
  - Las tendencias deterministas admiten ruptura de nivel, de pendiente o de ambas.
  - Para el HP y el Kalman se avisa (`break_bias`) y se marcan las observaciones a menos de 2 años de la ruptura.
  - Siempre se avisa además del sesgo de final de muestra (`endpoint_bias`).
- **Datos sintéticos.**
  - Los genera `engine/tools/make_synthetic.py` (semilla fija), a partir de un potencial conocido con estos rasgos: frenazo de la PTF en 2015, caída en 2020, tipo fijo a 6,96 entre 2011T4 y 2025T3 y flexible a ≈ 12,5 después.
  - Incluyen la verdad (`Y_P_true`, `gap_true`) para medir la precisión de cada método.
  - La cabecera declara `sintetico: si`, y la API antepone el aviso `synthetic_data` a todos los resultados.
  - Las rupturas del fichero son **ilustrativas**.

### D-24 · Datos de Bolivia (etapa 6)
`engine/tools/fetch_bolivia.py` descarga las fuentes en `data/bolivia/raw/<fecha>/`, con una carpeta por fuente y un `manifest.json` con la URL y el SHA-256 de cada fichero. Después construye los CSV de forma determinista: `tests/test_bolivia_data.py` comprueba que se reconstruyen byte a byte.

**Cambio de base del INE.** El INE publica ahora las cuentas nacionales con **año de referencia 2017** (volumen encadenado, SCN 2008), no a precios de 1990 como se preveía.
- La serie trimestral publicada empieza en 2017T1. El cuadro descargable 03.03 (por tipo de gasto) llega a **2025T2**. Los cuadros por actividad, que llegan a 2026T2, no tienen enlace directo en la web.
- No se encontró publicada la retropolación a 1990 que recomendaba la misión del FMI (prevista para marzo de 2026).
- La serie anual del **Banco Mundial (WDI)** ya está en la base 2017 desde 1960. Su valor de 2017 coincide con la suma de los trimestres del INE (comprobado en los tests, ±0,2 %). Por eso es la **serie principal**.

**Construcción de `bolivia_anual.csv`:**
- **Y:** PIB real del WDI, en millones de Bs (ref. 2017).
- **pi:** inflación del IPC.
- **i:** **tasa pasiva** del sistema financiero. Es una aproximación: el BCB no ha tenido una tasa de política tipo Taylor. La tasa activa va en `i_activa`.
- **pi_e:** no se observa. El Kalman usa la inflación del año anterior, y la vía B usa π* si no se indica.
- **L:** población activa × (1 − desempleo) del WDI, desde 1991.
- **K:** inventario permanente con la FBKF del WDI y la δ anual de PWT 11.0 (la última δ disponible a partir de 2024), con $K_{1960}$ por el método de Harberger. Así, K está en las mismas unidades que Y. El capital de PWT (`K_pwt`, en precios de 2021) queda como contraste.
- **α sugerido:** 1 − la participación media del trabajo en PWT (1990–2023) ≈ **0,49**. El valor 0,3 del paper subestima la participación del capital en Bolivia.
- **inicio_sugerido: 1990.** Con la hiperinflación de 1984–85, el Kalman con Phillips da κ ≈ 4,8. La vía C usa este inicio si la petición no indica otro, y avisa con `suggested_start`.

**Las otras dos series:**
- `bolivia_anual_con_proyecciones.csv` añade 2026–2031 con el crecimiento y la inflación del WEO de octubre de 2026. Están marcados con `Y_proyeccion = 1` y sirven para atenuar el sesgo de final de muestra del HP. **No son datos observados**, y la cabecera lo dice.
- `bolivia_trimestral.csv` usa el INE, desestacionalizado con STL robusto sobre ln Y, porque el cuadro no trae la serie ajustada. Incluye `Y_nsa`. Es corta (2017T1–2025T2) y no tiene empleo, así que la función de producción no se aplica.

**Resultados iniciales (2025, desde 1990, α = 0,489):**

| Método | Gap 2025 |
|---|---|
| HP | −3,5 % |
| Función de producción | −1,3 % |
| Kalman sin Phillips | −0,2 % |
| Tendencia lineal | −5,4 % |
| Tendencia log-lineal | −13,5 % |

La tendencia log-lineal no capta el freno del crecimiento después de 2014.

En la función de producción, el crecimiento potencial medio desde 1990 es del 3,2 % anual: capital 1,8 puntos, trabajo 1,3 y PTF 0,2.

**Interpretación del Kalman con Phillips.** Con datos desde 1990 la κ estimada es negativa (aviso `kappa_sign`): la inflación de 2024–2025 (5 % → 19,5 %) coincide con un gap negativo. Es inflación de presión cambiaria (efp y θ en la ec. 26), no de demanda. Para Bolivia se recomienda el Kalman **sin** Phillips (`"kalman_phillips": false`), o interpretar su resultado con cautela.

**Vía B con la calibración del paper (2024):** Phillips +1,5 %, Taylor −9,9 %, IS −1,9 %. La gran dispersión indica que la calibración del paper y la tasa pasiva como $i$ no describen Bolivia: hará falta un **preset propio de Bolivia** (pendiente).

**Pendiente de las fuentes:**
- los cuadros trimestrales por actividad del INE hasta 2026T2;
- las series mensuales del BCB (tasas, tipo de cambio desde el 29-jun-2026) y del IPC del INE.

Se pueden añadir como CSV en `data/bolivia/` con el mismo formato de cabecera.

### D-25 · Preset "bolivia": calibración propia (aprobada por el usuario: "haz lo mejor para la calibración")
`engine/tools/calibrate_bolivia.py` genera `engine/calibrations/bolivia.json` a partir de `data/bolivia/bolivia_anual.csv`. En el campo `source` de cada parámetro quedan el coeficiente, el error típico, la t y la muestra. Los tests están en `tests/test_bolivia_calibration.py`.

**1. Largo plazo, con datos:**
- ratios medios de 2010–2024 (WDI): c = 0,655, γ = τ = 0,158, ψ = 0,198, x = 0,298;
- nx = −0,011 por residuo (D-12) e im = 0,309, que coincide con el WDI;
- α = 0,489 (PWT), δ = 0,064 (PWT, 2010–2023) y L = 6 773 miles de ocupados (2025);
- A_N, A_X y L_N según la calibración coherente D-17.

**2. Y^P:** 337 669 millones de Bs de 2017. Es la mediana del potencial de 2025 según el HP (341 189), la función de producción (333 867) y el Kalman sin Phillips (337 669, con la persistencia del ciclo acotada, D-26). La primera versión daba 333 867, con un Kalman de 330 116 en la raíz unitaria.

**3. Corto plazo:** MCO con datos anuales 1991–2024. El gap es la media del HP y la función de producción, y cada ecuación del modelo se estima en desviaciones respecto de Y^P. Se exige el signo correcto y t > 1; si no, se usa el valor del paper.

| Parámetro | Valor | Origen |
|---|---|---|
| σ_cyc | 0,39 | estimado: mpc(1−τ) = 0,51, t = 4,6 |
| im_cyc | 0,63 | estimado, t = 4,4 |
| η_x | 0,084 | estimado, t = 3,0; exportaciones de gas y minerales, poco sensibles a q |
| φ_Ir | −0,073 | estimado, t = −2,3, con el gap como control del acelerador |
| η_im | −0,4 | del paper: la estimación tiene signo contrario y t = 0,9 |
| θ | 0,1 | del paper: con el tipo fijo, Δln S apenas varía y no lo identifica |
| η | 5 | de la hoja Macronia: la pendiente de Phillips estimada es plana (0,027, IC 95 % ≈ [−0,45; 0,50]); el 0,7 del paper (pendiente 1,43) queda fuera |

**4. Política y anclas:**
- β_π = 1,5, β_gap = 0,5 y β_efp = 1, del paper: el BCB no siguió una regla de Taylor.
- π* = 5 %: inflación del WEO para 2031, como ancla de medio plazo.
- r̄ = 4,57 %: media 2006–2025 de la **tasa activa real**.

**Cambio en los datos.** `i` pasa a ser la **tasa activa** (coste del crédito, la que entra en la IS); la pasiva queda en `i_pasiva`. Corrige lo dicho en D-24.

**Discrepancia conocida.** Con estos α, δ, τ y r̄, el estado estacionario (ec. 45) da ψ = 0,241, frente al 0,198 de los datos. Igualarlo exigiría r̄ ≈ 6,95 %. Se mantiene el ψ observado para el corto plazo; la sección 3 muestra el del modelo.

**Kalman sin Phillips por defecto para Bolivia.** La cabecera del CSV lleva `kalman_phillips: no`, y la vía C lo respeta si la petición no dice otra cosa (aprobado por el usuario).

**Vía B con datos de Bolivia.** Sin expectativas observadas se usa πᵉ = π del año anterior (aviso `pi_e_adaptive`). Aun así, la inversión del modelo es poco fiable para Bolivia:
- la IS da gaps casi constantes, de alrededor de −2 %;
- la Phillips sigue la inflación de origen cambiario (en 2025 daría +72 %);
- la Taylor no describe la política del BCB del periodo fijo.

**Para Bolivia se recomienda la vía C.** La vía B sirve como diagnóstico, o con valores introducidos a mano: πᵉ y un efp que recoja la prima del mercado paralelo.

### D-26 · Kalman: persistencia del ciclo acotada (φ1 + φ2 ≤ 0,95) (etapa 7)
Con los datos anuales de Bolivia, el AR(2) del ciclo llegaba por máxima verosimilitud a la raíz unitaria (φ1 + φ2 = 0,99999). En ese caso:
- el potencial y el ciclo dejan de estar identificados por separado;
- la varianza del ciclo sigue siendo difusa: bandas del 95 % entre −100 % y 10²⁴ %;
- Y^P depende del punto en que se detenga el optimizador.

**Decisión:** se reparametriza el AR(2) como s = φ1 + φ2 = m·tanh(u₁), con m = 0,95 (`MAX_PERSISTENCE` en `engine/potential/kalman.py`), y φ2 ∈ (−m, (1+s)/2) mediante una logística. Así se cumplen siempre las tres condiciones del triángulo de estacionariedad y la persistencia queda acotada (vida media del ciclo ≤ ≈ 13 periodos).

**Efecto en Bolivia:** φ1 + φ2 = 0,95 (en la cota, con el aviso `kalman_persistent_cycle`). El Y^P de 2025 pasa de 330 116 a 337 669, con un gap de −2,5 %, entre el del HP (−3,5 %) y el de la función de producción (−1,3 %). Las bandas son anchas pero finitas, y la interfaz recorta el eje del gap a las estimaciones puntuales. El preset `bolivia` se regeneró (D-25). Tests: `test_kalman_cycle_persistence_is_bounded`; los tests con datos sintéticos (corr. ≥ 0,98 con el potencial verdadero) siguen en verde.

### D-27 · Extensiones de Macronia en la economía cerrada y con tipo fijo (etapa 8)
Los parámetros del modelo ampliado (φ_Cr, φ_Icyc, g_cyc, spreads, ρ) y los shocks dd_c y dd_i solo están definidos con tipo flexible (ec. A1–A6). Con el preset `macronia_expanded`, la economía cerrada y el modo fijo no se podían dibujar.

**Decisión:** en esos dos modos, la interfaz los toma como 0 y lo avisa (aviso `extensions_ignored`, informativo). El motor no cambia: sigue rechazando la combinación, así que la paridad con Python no se ve afectada. La sustitución la hace `solveScenarios` en `web/assets/js/ui/plot.js`.

### D-28 · Fig. 7 (EML): cómo se elige el contraejemplo (etapa 8)
La Fig. 7 compara una relajación r^DISC = −2 % con la condición EML (35) satisfecha y con la condición incumplida. El paper no da los parámetros del segundo panel. Se construye a partir de la calibración actual, variando solo η_nx = η_x − η_im (η_im fijo) hasta invertir el signo de la EML.

Se toma el primer valor cuya EML tenga al menos la mitad de la intensidad de la calibración actual. Si ninguno llega, se toma el de mayor intensidad. Con `paper_open`: η_nx = 0,04, EML = −0,082 y ΔNX = −0,165 p.p. (frente a +0,303 p.p. con la calibración del paper).


### D-29 · Exportaciones: qué se exporta y cómo (etapa 10)
**Qué datos.** El CSV y la hoja de datos del Excel contienen lo que el gráfico dibuja realmente: las trazas de Plotly en las unidades elegidas, con los títulos de los ejes como unidades de cada columna, y las tablas HTML del panel. Así lo exportado coincide siempre con lo que se ve.
- Las series ocultas en la leyenda también se exportan, marcadas como «oculta».
- En el Excel, los parámetros, los escenarios y los resultados se guardan en unidades internas (fracciones) con formato de porcentaje, así que el valor exacto se conserva.

**Resultados recalculados en Python.** El Excel y el informe recalculan los resultados con el motor Python de referencia, aplicando también la regla D-27. Los comparan con los del navegador y muestran la diferencia relativa máxima en la hoja «Información» o en la portada (comprobación de paridad en uso real).

**CSV.** Dos variantes:
- «Excel en español»: separador «;» y coma decimal;
- «estándar»: separador «,» y punto decimal.

Ambas llevan BOM UTF-8 y una cabecera de metadatos con líneas que empiezan por «#».

**Sin ficheros temporales.** Python genera el fichero en memoria y lo devuelve en base64 dentro del JSON; PHP lo envía como descarga binaria. Por eso `storage/tmp` no hace falta, y no hay permisos para Apache ni limpieza que gestionar. El cuerpo de la petición admite hasta 24 MiB, porque lleva las imágenes PNG de los gráficos.

**PDF.**
- **Fórmulas.** Reportlab no interpreta KaTeX. Las fórmulas de las explicaciones se traducen a texto con subíndices y superíndices (`tex_to_markup` en `engine/export/report_pdf.py`).
- **Fuentes.** Van incluidas en `engine/export/fonts`: Noto Sans para el texto y DejaVu Sans para griego y símbolos matemáticos.
- **Gráficos.** Se insertan como PNG generados en el navegador (`Plotly.toImage`).
- **Explicaciones.** Python las lee de `web/content/es`, nunca de la petición del cliente.

### D-30 · Cuenta de capital, cuentas satélite y valor en riesgo de la hoja ampliada (etapa 11)
**Shock de cuenta de capital `ka`** (% de Y^P; positivo = entrada). La hoja hace `W19 = W20 + W21 − W22·J127`, con `J127 = 1/J125`, y `J125` es $\partial nx/\partial efp$ del modelo ampliado. Esto equivale a la condición de que, con tipo de cambio flexible y sin variación de reservas, un flujo de la cuenta financiera $ka$ exige $\Delta NX=-ka$.
- **Implementación** (`with_capital_account` en `open_economy.py` y `model.js`): $efp_{ka}=-ka/(\partial nx/\partial efp)$, con la pendiente calculada por diferencia finita sobre el propio modelo (lineal, así que es exacta). Vale para el modelo del paper y para el ampliado. Se devuelven `ka`, `efp_ka` y `coeffs.nx_efp`.
- **Tests:** `test_sheet_capital_account_d30` comprueba que la transcripción de J122/J125/J127 da 1/J125 = 1,15239…, y que ΔNX = −ka en ambos modelos.
- **Solo con tipo flexible.** En la cerrada y con tipo fijo, `ka` se toma como 0 con aviso (extensión de D-27).
- **Avisos:** `ka_no_effect` (error) si $\partial nx/\partial efp=0$; `ka_large_efp` si $|efp_{ka}|>10$ p.p. Esto ocurre, por ejemplo, en Bolivia, donde $\partial nx/\partial efp\approx0{,}04$ y una salida del 2 % del PIB requiere un efp del 50 %.

**Cuentas satélite** (`engine/model/accounts.py` = `web/assets/js/engine/accounts.js`). Reproducen el **modo A** de las hojas *Fiscal and CB Dashboard* (filas 3–77) y *External Sector Dashboard* (filas 3–95) a partir del equilibrio flexible:
- nivel de precios y PIB nominal;
- ingresos, gasto, deuda pública con regla de medio periodo, financiamiento interno, del banco central y externo;
- base monetaria con demanda de dinero y balance del banco central, con RIN, crédito al gobierno, otros activos internos netos y esterilización;
- inflación externa y tipo de cambio nominal;
- comercio en USD y tasa en USD;
- deuda externa, cuenta corriente, cuenta financiera, PII, saldo primario que estabiliza la deuda y suficiencia de reservas.

Los saldos iniciales se guardan como **proporciones** de Y^P o del PIB anterior en USD (Y^P/S₋₁), así que valen para cualquier calibración:
- `macronia_expanded` los trae de las celdas, en el bloque `accounts`, con su procedencia (`extract_calibration.py`);
- `bolivia` solo fija S₋₁ = 12,5 Bs/USD; el resto son los de Macronia, porque aún no hay datos de balanza ni de deuda;
- en los demás presets se usan los de Macronia.

Son parámetros de la barra lateral (grupo «Cuentas satélite y riesgo»). No afectan al equilibrio.

**Nuevos shocks:**
- `fx_res`: intervención cambiaria, Δ reservas en % del PIB anterior en USD (= celda L55, que en la hoja es una constante pegada en alt(i)). Solo afecta a las cuentas: el equilibrio con tipo flexible no depende de las reservas en este modelo.
- `ka`: el flujo de la cuenta financiera descrito arriba.

**Convenciones:**
- el $\ln TT$ directo se atribuye al precio de exportación (W25), y `px_dev`/`pim_dev` a los precios;
- el $efp$ directo y `rp_dev` entran en la tasa en USD (W20/W21); el `efp_ka` inducido por `ka` no entra (como en la hoja, que usa W20 y W21, no W19);
- la esterilización se mide frente al equilibrio sin shocks.

**Valor en riesgo** (*Streamlined Dashboard*, filas 77–153). efp y ln TT se tratan como normales. Para el VaR al 1 %, 5 % y 10 %:
- impacto en el gap = $\partial gap/\partial efp$ y $\partial gap/\partial\ln TT$ del modelo por el cuantil;
- «doble golpe» con las correlaciones (a), (b) y (c), con efp inducido $\max(
ho\,TT_\alpha,0)$;
- probabilidades de los shocks de cada escenario.

$\Phi$ y $\Phi^{-1}$ están implementadas a mano (`normal.py`/`normal.js`: serie de Marsaglia y AS241) para que la paridad sea exacta; coinciden con NORMINV de Excel (0,08142217559142943).

**Errores de la hoja corregidos** (todos en `erratas.md` §12). `tests/test_accounts.py` los reproduce con un indicador en una transcripción literal, celda a celda, y comprueba que cambian exactamente lo documentado:
- (a) **J38** (columna base) resta `X155`, una celda vacía: solo esa columna no ajusta la tasa en USD por la inflación externa de los TT. Aquí se ajusta siempre (`usd_rate_fix` = V159).
- (b) **J48/L48**: la deuda a corto plazo vuelve a sumar la variación de reservas, que ya está en J40 = −J28 + J55. Se cuenta una vez, y así la balanza de pagos cuadra.
- (c) **J95** «reservas en meses de importaciones» divide por las exportaciones (J30). Se usan las importaciones.
- (d) **L9** (alt(i)) suma dos veces el shock de impuestos Y9; J9 y N9, una vez. Se cuenta una vez.
- (e) **N132** usa NORMINV(1 − 0,909), el cuantil del 9,1 %, para el «10 %». Se usa el 10 %.
- (f) **R136–R138** omiten el suelo en 0 del efp inducido. Se aplica en todos los casos.
- (g) **N120–N122** («VaR conjunto») son un producto de cuantiles, que no es un cuantil de la distribución conjunta. No se reproducen.
- (h) Valores pegados en la hoja: L55 = −1,427 (intervención de alt(i)) y N42 = 23,19 (alt(ii)). L55 se reproduce con `fx_res`.
- (i) No se implementan los modos B («DO NOT USE») y C (con valores pegados), ni la opción V158 «model consistent fix».

**Verificación con los valores guardados en el libro** (alt(i), Y^P = C13). Coinciden a 1e-12:
- L65 = 35,5703; L68 = 12,0967; L71 (esterilización) = 4,4297; L77 = 0,10911;
- deuda externa L68 = 120,856; reservas 11,906; J28 = −3,4583;
- N89, N111, P141, R141 y P142 exactos.

Con shocks no nulos, la transcripción literal coincide con el motor en 8 combinaciones aleatorias. La paridad JS ↔ Python cubre 30 casos (`golden_accounts.json`) con presets y parámetros aleatorios.

