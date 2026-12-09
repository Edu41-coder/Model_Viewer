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
> **Desde la etapa 13 (D-31):** los tres CSV forman el paquete de país `storage/countries/BOL/` (`anual.csv`, `anual_con_proyecciones.csv`, `trimestral.csv` y `country.json`), que el usuario puede borrar. La descarga de diciembre de 2026 está congelada en `tests/fixtures/bolivia_raw/`, y las nuevas van a `storage/cache/raw/BOL/`. `fetch_bolivia build` reconstruye el paquete aunque se haya borrado, y `calibrate_bolivia` (o `calibrate_country BOL`) su calibración (etapa 13.4). Abajo se conservan los nombres originales de los ficheros.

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
- `bolivia_trimestral.csv` usa el INE, desestacionalizado con STL robusto sobre ln Y, porque el cuadro no trae la serie ajustada. Incluye `Y_nsa`. Era corta (2017T1–2025T2); desde D-36 se retropola a 1990T1 con el cuadro 01.01.01 (base 1990). No tiene empleo, así que la función de producción no se aplica.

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

Se pueden añadir como CSV al paquete de país `BOL` con el mismo formato de cabecera (D-31).

### D-25 · Preset "bolivia": calibración propia (aprobada por el usuario: "haz lo mejor para la calibración")
`engine/tools/calibrate_bolivia.py` genera `engine/calibrations/bolivia.json` a partir de la serie anual de Bolivia (desde D-31, `countries/BOL/anual`). En el campo `source` de cada parámetro quedan el coeficiente, el error típico, la t y la muestra. Los tests están en `tests/test_bolivia_calibration.py`.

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


### D-31 · Datos de otros países: paquetes de país, importación, validación y borrado (etapa 13, aprobada por el usuario, 7-dic-2026)
El usuario puede cargar los datos de cualquier país, guardarlos o borrarlos, y la aplicación comprueba que sean correctos antes de usarlos. Bolivia deja de ser un caso especial y pasa a ser un país más.

**Paquete de país.** Cada país es una carpeta `storage/countries/<ISO3>/` (fuera de `data/`, que sigue siendo de solo lectura para las hojas Excel y los datos de ejemplo):
- `country.json`: nombre, ISO3, moneda y año base, `S_nominal`, régimen cambiario y fecha de cambio de régimen, rupturas, π*, año de inicio sugerido, α sugerido, Kalman con o sin Phillips, fuentes y fecha de descarga;
- `anual.csv` y, opcionalmente, `trimestral.csv`, en el formato de `engine/potential/data.py` (cabecera de metadatos + columna `periodo`);
- `calibration.json` (opcional): preset para las secciones 1–4;
- `validation.json`: último informe de verificación.

Los identificadores de conjunto pasan a ser `countries/<ISO3>/<nombre>` y se validan con expresión regular contra la lista de paquetes existentes: nunca se aceptan rutas del usuario. Solo Python escribe en `storage/countries/`.

**Importación (las dos vías, a elección del usuario):**
1. **Descarga automática por código ISO3:** generalización de `fetch_bolivia` (WDI, WEO, PWT 11.0). Da la serie anual. El fichero de la PWT (5,6 MB, todos los países) se guarda una sola vez en una caché compartida (`storage/cache/`), que se puede vaciar.
2. **Subida de un CSV** con el formato de la plantilla descargable (series trimestrales o de fuentes nacionales).

Lo importado queda en un área provisional (`storage/countries/_staging/`) hasta que el usuario lo guarda. Un asistente de diálogos pide los valores que el modelo necesita y que los datos no traen (moneda, tipo de cambio nominal, régimen y fecha de cambio, rupturas, π*, inicio, α, Kalman con o sin Phillips), con un valor sugerido a partir de los datos cuando es posible.

**Validación en tres niveles** (informe con errores y avisos explicados en español):
- **Estructura (bloquea el guardado):** columna `periodo` e `Y` obligatorias, números válidos, periodos consecutivos sin duplicados y de una sola frecuencia, metadatos mínimos, tamaño máximo.
- **Plausibilidad (avisa):** unidades (tasas en % en lugar de fracción), positividad (Y, K, L, S), participación del trabajo entre 0 y 1, saltos atípicos, huecos interiores, identidad Y = C + I + G + X − IM y suma de ratios, coherencia anual–trimestral, longitud mínima por método y columnas que faltan para cada vía.
- **Coherencia con el modelo (avisa):** calibración de prueba y restricciones existentes (den < 0, φ_Ir − η_nx < 0, 0 < σ_cyc < 1, Marshall-Lerner, EML), y dispersión de la vía B.

Coherente con la regla general: las restricciones del modelo avisan sin bloquear; solo los errores de estructura impiden guardar.

**Guardar o borrar.** Varios países pueden convivir guardados y se elige el activo con el selector «País». Al importar un país nuevo, un diálogo propone **guardar o borrar** los datos del país actual (con la opción de exportarlos antes en zip). El **borrado es real** (decisión del usuario, para no acumular datos), también para Bolivia, y se confirma antes. «Gestionar países» muestra lo que ocupa cada país.

**Calibración opcional.** Al guardar, el usuario elige si se genera también el preset del país para las secciones 1–4 (generalización de `calibrate_bolivia`, D-25). La lista de presets pasa a ser dinámica: presets fijos del paper + países con calibración.

**Sin países.** Si se borran todos, las secciones 1–4 siguen con los presets del paper y la sección 5 solo dispone de los datos sintéticos (siempre etiquetados como tales), con el aviso «No hay ningún país cargado» y un botón para importar uno.

**Descarga por ISO3 (etapa 13.3, `engine/tools/fetch_country.py`).** Reutiliza las lecturas y la construcción de `fetch_bolivia` (`annual_table`), con lo que los números son idénticos a los de Bolivia para los mismos datos (test). Detalles:
- WDI y WEO se descargan en paralelo a `storage/cache/raw/<ISO3>/<fecha>/` (≈ 5 s). Se añade el PIB a precios corrientes (NY.GDP.MKTP.CN) para detectar el **año base**: el año en que el PIB en volumen coincide con el corriente (Perú: 2007).
- La PWT 11.0 se descarga una sola vez y se extrae a `storage/cache/pwt/pwt110_paises.json` (1,8 MB). El xlsx (5,6 MB) se borra: leerlo cuesta ≈ 20 s por país y el extracto se lee al instante. Para Bolivia, el extracto da exactamente lo mismo que el xlsx (test).
- Lo que falta queda vacío y se lista: sin REER no hay q (Perú); sin FBKF suficiente no hay K; sin δ de la PWT se usa δ = 0,05 (paper).
- **Valores sugeridos** para el asistente: nombre y moneda en español para una lista de países (si no, el nombre en inglés del WDI); S_nominal = último tipo de cambio oficial del WDI; α = 1 − participación media del trabajo (PWT, 1990–2023); **inicio = 2 años después del último con inflación > 40 %** (criterio de D-24; Perú: 1995); π* = inflación del WEO en el último año proyectado; Kalman con Phillips (como el paper); régimen «flexible», que el usuario debe confirmar.
- El borrador queda en `storage/countries/_staging/<token>/` (se borra solo al cabo de 24 h). `engine/countries/package.py` copia a las cabeceras de los CSV los valores de `country.json` (rupturas, régimen, inicio, α, Kalman), que es la fuente de verdad.
- Al borrar un país también se pueden borrar sus descargas (`purge_raw`).

**Calibración por país (etapa 13.4, `engine/countries/calibrate.py`).** Es el método de D-25 con los valores por defecto calculados a partir de los datos: medias de largo plazo de los últimos 15 años con ratios; r̄ de los últimos 20 años con tasa activa; muestra de estimación desde el primer año con función de producción (si no, el primero) hasta el último con consumo; cada regresión usa los años de esa muestra que tienen todos sus datos (mínimo 8). Si falta una serie (p. ej. q en Perú), el parámetro toma el valor del paper con la razón. Con los textos de Bolivia (`calibrate_bolivia.py`, SPEC) se obtiene el mismo JSON byte a byte, y sin ellos los mismos valores (test).
- La calibración de Bolivia pasa de `engine/calibrations/bolivia.json` a `storage/countries/BOL/calibration.json`: si se borra Bolivia, desaparece también su preset. El id de los demás es `country_<iso3>` y no puede tapar un preset fijo.
- El modo del preset sigue el régimen de `country.json` (fijo → modo fijo).
- **Avisos** (`estimation.warnings`, que el validador muestra): r̄ fuera de [−2 %, 8 %] (Perú: 14,2 %, por el diferencial de la tasa activa); ψ de estado estacionario a más del 50 % de la observada; 4 o más parámetros de corto plazo sin estimar.

**API web (etapa 13.5, `web/api/countries.php` → `engine/countries/api.py`).** Una sola entrada con acciones en lista blanca. El flujo del asistente es: `download` o `upload` (borrador con valores sugeridos y validación) → `update` (valores del modelo y líneas `# fuente` y `# unidades` de los CSV) → `validate` (con calibración de prueba si se pide) → `save` (solo sin errores; `replace` para sustituir un país ya guardado, `calibrate` opcional y `delete_current` para borrar el país actual en la misma operación) o `discard`. Otras acciones: `delete` borra el paquete y sus descargas, `export` y `upload_package` sirven de copia de seguridad (zip con solo los nombres de un paquete y sin rutas), y `cache` vacía la caché. Al subir CSV se aceptan BOM y finales de línea de Windows; el nombre de la serie sale de la frecuencia (anual, trimestral, anual_con_proyecciones).

**Interfaz (etapa 13.6, `web/assets/js/ui/countries.js`).** La barra superior tiene el grupo «País:» (selector de los países guardados), «Importar…» y «Gestionar…».
- **Selector «País».** Al cambiar de país, la sección 5 pasa a la serie por defecto de ese país, y se pregunta si se carga también su calibración en las secciones 1–4 (si la tiene).
- **Asistente de importación (5 pasos).**
  1. Origen: código ISO3, CSV (con plantilla descargable) o zip exportado antes.
  2. Valores del modelo: campos con la sugerencia y su razón, y fuente y unidades de cada CSV, que son obligatorias.
  3. Verificación: informe de los 3 niveles, con calibración de prueba opcional.
  4. Países guardados: conservar o borrar cada uno, con exportación previa opcional, y confirmación si se sustituye un país existente.
  5. Guardar: con o sin calibración, y si se usa el país al cerrar.

  Tras guardar, la página se recarga para incorporar el preset nuevo. El estado pendiente se guarda en `store.pendingPreset`, y un aviso en `sessionStorage` confirma el cambio.
- **«Gestionar países».** Tabla con Usar, Exportar, (Re)calibrar, Quitar calibración y Borrar (con confirmación), el espacio ocupado y «Vaciar la caché».
- **Sin países.** La sección 5 muestra el recuadro «No hay ningún país cargado» con el botón «Importar un país…» y pasa a los datos sintéticos.
- **Cabeceras.** `package.sync_header` solo añade α y Kalman a la serie anual (la trimestral no tiene K ni π). Así, un paquete exportado y reimportado queda idéntico byte a byte (test).
- **Prueba en el navegador.** `web/tests/countries_test.html` imprime «PAISES OK» y recorre todo como un usuario: sube un CSV de prueba (ZZT), lo guarda con calibración, lo gestiona y lo borra. Después exporta, borra y restaura Bolivia desde el zip. Con `?skipdelete=1` no toca Bolivia.

**Tests independientes del usuario.** Los tests usan una **copia congelada** de los CSV de Bolivia y de su calibración en `tests/fixtures/`, de modo que borrar Bolivia en la interfaz no rompe las pruebas.

### D-32 · Tasa de interés para r̄ en la calibración de otros países (etapa 14, aprobada por el usuario, 8-dic-2026)
**Problema.** La calibración automática (D-31, 13.4) toma r̄ como la media de la tasa **activa** real (i − π) de los últimos 20 años, igual que Bolivia (D-25). En países con un diferencial bancario alto el resultado no es una tasa neutral. Con los datos de Perú (descarga del 8-dic-2026):

| Serie (tasa real = i − π) | 2006–2025 | 2016–2025 | ψ de estado estacionario (ec. 45) |
|---|---|---|---|
| Activa (WDI `FR.INR.LEND`) | 14,2 % | 10,5 % | 0,109 |
| Pasiva (WDI `FR.INR.DPST`) | 0,5 % | −0,2 % | ≈ 0,43 |
| Política monetaria (BIS, desde 2003) | 0,6 % | 0,3 % | ≈ 0,41 |
| Implícita por la inversión observada | 4,9 % | — | 0,220 (= observada) |

La activa subestima el capital de largo plazo a la mitad; la pasiva y la de política lo sobrestiman al doble. La implícita, r̄ = α(1 − τ)δ/ψ − δ (ec. 45 despejada), cuadra la ψ observada, pero no es una tasa de mercado.

**Decisión.**
- **Nueva fuente: tasa de política monetaria del BIS** (*Central bank policy rates*, flujo `WS_CBPOL`, mensual, fin de periodo; API pública sin clave). Se descarga con el país y se guarda como columna `i_pol` (media anual de los datos mensuales, en fracción). Si el BIS no tiene el país (responde 404: Bolivia, Ecuador y otras economías dolarizadas…), no se añade la columna y la descarga sigue; no es un error. Si el BIS no responde, se anota en el manifest y el asistente lo indica.
  - Un año cuenta si tiene al menos 6 meses con dato (Perú: la serie empieza en sep-2003, así que el primer año es 2004).
  - **Zona del euro:** la serie nacional se interrumpe al entrar en el euro (España, en 1999). Desde el año de entrada se usa la tasa del BCE (área `XM` del BIS); la tabla `EURO_JOIN` de `fetch_country.py` da los años.
  - El código ISO2 que pide el BIS se toma de la propia respuesta del WDI, sin tablas de equivalencias.
  - Tests sin conexión con la respuesta real del BIS para Perú, congelada en `tests/fixtures/bis_cbpol_PE.csv`.
- **Elección de la serie en `country.json`** (`r_bar_source`), editable en el asistente y en «(Re)calibrar»:
  - `auto` (**por defecto en los países nuevos**, opción (a) elegida por el usuario): la tasa de política si tiene al menos 8 años con π en la muestra; si no, la pasiva; si no, la activa; si no hay ninguna, el valor del paper (2 %);
  - `policy`, `deposit` o `lending`: esa serie;
  - `implied`: la implícita por la inversión observada (ec. 45);
  - `manual`: un valor escrito por el usuario (`r_bar_manual`, en fracción).
- **Compatibilidad: sin el campo, `lending`.** Así Bolivia (D-25) y los países guardados antes de la etapa 14 se calibran exactamente igual. **Bolivia no cambia** (decisión del usuario): su calibración sigue con la tasa activa y su JSON es idéntico byte a byte.
- **La misma serie en todo el país:**
  - La **regresión de la inversión** usa la tasa real de la serie elegida. Con `implied` o `manual`, usa la serie de mercado que elegiría `auto`.
  - La **vía B** (regla de Taylor, sección 5) usa también la tasa nominal de esa serie.
- **Comparación siempre visible.** El informe de calibración incluye una tabla con el r̄ de cada opción disponible, su muestra y la ψ de estado estacionario que implica. El asistente la muestra junto al selector.
- **Avisos.** Se mantienen los de r̄ fuera de [−2 %, 8 %] y de ψ alejada de la observada, ahora con el nombre de la serie y una pista: el valor implícito que cuadraría ψ.

**Implementación (14.2).**
- **Funciones** (`engine/countries/calibrate.py`):
  - `rate_options` calcula, para cada opción, r̄, el número de años, la muestra y la ψ de estado estacionario, α(1 − τ)δ/(r̄ + δ).
  - `auto_rate_source` aplica la regla automática.
- **Texto en el preset:** el informe (`estimation`) guarda `r_bar_source` (opción pedida, opción usada y serie de la regresión) y `r_bar_options`. El origen de r̄ (`params.r_bar.source`) cita la serie y su muestra.
- **Bolivia:**
  - Su SPEC lleva `legacy_report`: mientras use la activa, su JSON no incluye la tabla y queda idéntico byte a byte.
  - Si el usuario cambia su opción en «(Re)calibrar», se calibra con la nueva y con la tabla. Al volver a la activa (quitar el campo), recupera exactamente su JSON (test).
- **Países nuevos:** se crean con `r_bar_source = "auto"`, tanto por descarga como por CSV. Los campos se editan en el borrador (`update`) y en un país guardado con `{"action": "calibrate", "iso3": …, "r_bar_source": …, "r_bar_manual": …}`, que actualiza `country.json` antes de calibrar.
- **Validación de `country.json`:** opción válida, `r_bar_manual` obligatorio con `manual` y entre −0,05 y 0,20.
- **Avisos:** si se pide una serie sin datos, r̄ toma el 2 % del paper y se avisa. Los avisos de r̄ y de ψ añaden el valor implícito que cuadraría la inversión.
- **Perú (8-dic-2026):**
  - Con `auto` toma la tasa de política: r̄ = 0,63 % (2006–2025, 20 años), φ_Ir = −0,43 estimado y ψ de estado estacionario 0,414 frente a 0,220 observada (con aviso).
  - Con `implied`: r̄ = 4,9 %, ψ = 0,220.
  - Con `lending`: 14,2 %, como antes.

**Interfaz (14.3, `web/assets/js/ui/countries.js`).**
- **Componente `rateChooser`:** tabla con las seis opciones, cada una con su r̄ real, sus años y su muestra, y la ψ de largo plazo; un botón de opción por fila, la ψ observada y una explicación. «Automática» indica la serie que resuelve, y las opciones sin datos aparecen desactivadas.
- **Asistente:**
  - En el paso 2, el campo «Tasa para r̄» y el valor manual.
  - En el paso 3, tras «Comprobar con una calibración de prueba», la tabla del país con «Usar la opción marcada y recalibrar».
- **«Gestionar países»:** «Recalibrar…» abre la tabla con la opción guardada (acción `rate_options`) antes de calibrar. Sin calibración guardada, la tabla se calcula sin escribir nada. Si no cambia la opción, no se toca `country.json`; en Bolivia, elegir la activa quita el campo.
- **Prueba:** `countries_test.html` comprueba la tabla (6 opciones, «automática» → pasiva sin BIS), recalibra con la implícita en el asistente y con la pasiva desde «Gestionar».

**Vía B (14.4, `engine/potential/api.py`).**
- **Paquetes de país.** `_obs_from_dataset` toma `i` y su valor anterior, `i_{t−1}`, de la serie que da `calibrate.market_series`: la de r̄ si es una tasa de mercado con datos; con `auto`, `implied` o `manual`, la que elige la opción automática en los últimos 20 años con π. Si al país le falta el campo (Bolivia), la activa.
- **Respaldo y avisos.** Si en ese periodo falta el dato, se usa la siguiente serie con dato (política → pasiva → activa) y se avisa (`i_series_fallback`). Con una serie distinta de la activa se añade un aviso informativo (`i_series`). La respuesta incluye `i_series` y la interfaz rotula el valor de `i`.
- **Sin cambios.** Si el usuario escribe `i` a mano, manda su valor. Los datos sintéticos y Bolivia dan exactamente lo mismo que antes.
- **Explicación.** `potential/b_bars.md` lo cuenta.

**Por qué (a) y no la implícita por defecto.** La regla de Taylor (25) y la IS (24) se expresan respecto a r̄. La tasa de política es la que fija el banco central y la más cercana a la tasa neutral que usa el modelo de corto plazo. El descuadre de largo plazo se avisa, y la alternativa implícita queda a un clic.

### D-33 · Datos mensuales, países del euro y aviso de estacionalidad (etapa 15, aprobada por el usuario, 8-dic-2026)
**Problema.**
- La aplicación solo entiende periodos anuales (1995) y trimestrales (1995Q1). Un CSV mensual da un error de estructura, aunque las series mensuales (las del BCB, los índices de actividad) son frecuentes.
- En un país del euro (España, por ejemplo) la política monetaria la fija el BCE para toda la zona: la regla de Taylor nacional no describe su caso, pero el asistente sugiere «flexible».
- La aplicación no desestacionaliza ni avisa si una serie trimestral está sin ajustar. Si se sube así, el ciclo estimado queda contaminado por la estacionalidad.

**Decisión.**
- **(a) CSV mensuales → trimestrales al importar.**
  - **Formatos de periodo:** se aceptan `2015-01`, `2015M01` y `2015M1`.
  - **Cuándo se agrega:** al subir el fichero, Python lo convierte en una serie trimestral (`engine/countries/monthly.py`). Solo se guarda la trimestral; la mensual original no se guarda, así que la aplicación sigue trabajando con dos frecuencias.
  - **Reglas por columna:**
    - Flujos (Y, Y_nsa, C, G, I, Itot, X, IM): **suma** por defecto, porque son flujos del mes. Si la serie es un índice (por ejemplo, un IGAE), el usuario elige **media** en el asistente.
    - Tasas, inflación, ratios, desviaciones (ln_tt, q, efp, ss), tipo de cambio y empleo: **media**.
    - Stocks (K): el **último mes** del trimestre.
    - Columnas desconocidas: media, con aviso.
  - **Trimestres incompletos:** solo cuentan los trimestres con los 3 meses. Los incompletos quedan vacíos (el último, en curso, se descarta) y se avisa.
  - **Cabecera:** el CSV resultante lleva `# agregado_de: mensual` y una línea `# agregacion:` con la regla de cada columna. Las rupturas mensuales (2026-07) pasan a su trimestre (2026Q3).
  - **Asistente:** muestra el resumen de la agregación.
  - **Implementación (15.3):** `monthly.aggregate(text, flows="sum"|"mean")` devuelve el CSV trimestral y un resumen (`summary_text` lo pone en español); `is_monthly` lo detecta y `MonthlyError` lleva el mensaje para el usuario. Detalles:
    - Formatos aceptados: también `2015m1` y `2015/01`. No se pueden mezclar frecuencias en un fichero; los meses repetidos y los valores no numéricos son error.
    - `Y_proyeccion` toma el máximo: el trimestre es proyectado si lo es algún mes.
    - Un valor vacío en cualquiera de los tres meses deja vacío ese valor del trimestre; no se rellena nada.
    - Los trimestres incompletos de los extremos se quitan. Los interiores quedan como fila vacía, para que la validación diga qué columnas tienen huecos (en Y bloquea el guardado) en lugar de «periodos no consecutivos».
    - Las rupturas ya anuales o trimestrales de la cabecera no cambian; las mensuales repetidas en un mismo trimestre se juntan.
    - Tests: `tests/test_monthly.py`.
  - **Implementación (15.4):**
    - **API:** la acción `upload` detecta los CSV mensuales y los agrega (`flows` por fichero: `sum` por defecto o `mean`). Devuelve `aggregated` y guarda el resumen en el borrador (`extra.aggregations`, por serie). Subir otra vez con `dataset` igual a la serie existente la sustituye (otra regla, sin crear `trimestral_2`). Si en su lugar se sube una serie no mensual, el resumen se borra. Los errores de lectura vuelven como `ApiError` con el nombre del fichero.
    - **Verificación:** muestra la línea informativa `from_monthly` con la regla. El aviso de formato de periodo explica cómo subir una serie mensual.
    - **Asistente** (`countries.js`):
      - En «Subir CSV» y en «Añadir otra serie», un selector para los flujos (suma o media).
      - En el paso 2, el recuadro «Series convertidas de mensual a trimestral» con el resumen y el selector para cambiar la regla. El texto mensual se conserva en memoria mientras el asistente está abierto.
      - Los textos que hablaban solo de la serie trimestral mencionan ahora la mensual.
    - **Tests:** `test_countries_api.py` (agregación, cambio de regla, guardado con cabecera, errores) y 5 comprobaciones más en `web/tests/countries_test.html`.
- **(b) Países del euro.**
  - **Sugerencias:** si el ISO3 está en `EURO_JOIN`, el asistente sugiere el **régimen fijo**, con la nota «miembro de la zona del euro desde AAAA: política monetaria del BCE», y una **ruptura anual** en el año de entrada. Valen tanto para la descarga como para el CSV.
  - **Calibración:** su preset sale en modo fijo, el que ya se usa para los regímenes fijos (D-31).
  - **Lo que no cambia:** el usuario puede dejar «flexible». La tasa para r̄ sigue siendo «automática», que en el euro es la del BCE desde la entrada (D-32).
  - **Implementación (15.2):** `fetch_country.euro_suggestions(iso3, spans)` da el régimen, las rupturas y los textos. La ruptura se pone solo en las frecuencias cuyos datos cruzan el año de entrada (`AAAA` o `AAAAQ1`). La usan `fetch_country.build` (descarga) y `api._suggest_from_files` (CSV).
  - **España (descarga del 8-dic-2026):** régimen fijo desde 1999-01-01, ruptura en 1999, S_nominal = 0,885 €/USD. Sin errores de validación. Preset en modo fijo, con r̄ = −0,81 % (BCE, 2006–2025) y aviso de ψ.
- **(c) Aviso de estacionalidad.**
  - **Qué se comprueba:** en cada serie trimestral, para Y y los flujos de demanda, se regresa Δln x sobre variables ficticias de trimestre.
  - **Cuándo se avisa:** si las ficticias explican una parte grande de la varianza y la prueba F es significativa, aparece el aviso «parece sin desestacionalizar», con la pista de subirla ajustada o renombrarla `Y_nsa`.
  - **Calibración del umbral:** con la serie de Bolivia; su `Y` ajustada no debe avisar y su `Y_nsa`, sí.
  - **Lo que no hace:** no desestacionaliza (eso queda para la fuente o para el script del país, como el STL de Bolivia).
  - **Implementación (15.1):** `validate.seasonal_test` y `_seasonality` (`engine/countries/validate.py`), aplicados a Y, C, G, I, Itot, X e IM de las series trimestrales. Aviso si R² ≥ 0,25 y p < 0,01, con al menos 12 variaciones (en las series de 40 o más variaciones, también si R² ≥ 0,10 y p < 0,001: D-35, 16.2). Con Bolivia: Y ajustada, R² 0,12 y p = 0,30 (sin aviso); Y_nsa, R² 0,36 y p = 0,005 (aviso si se llamara Y). Bolivia sigue con sus 3 avisos de siempre. *Desde D-36 (trimestral 1990–2025):* Y ajustada, R² 0,04 y p = 0,14 (sin aviso); Y_nsa, R² 0,73 y p ≈ 0; Bolivia queda con un solo aviso (2020T2–T3).

### D-34 · Años proyectados en la vía C del PIB potencial (aprobada por el usuario, 8-dic-2026)
**Problema.**
- La serie `anual_con_proyecciones` de cada país añade 2026–2031 con el crecimiento y la inflación del WEO (`Y_proyeccion = 1`). Sirve para atenuar el sesgo de final de muestra del HP (D-24), pero esos años no son datos.
- En la vía C no se distinguían de los observados en los gráficos.
- La tabla y «Usar este Y^P» tomaban el último periodo con potencial, que era el último proyectado (2031) en el HP, las tendencias y el Kalman. La función de producción se quedaba en 2025, porque no tiene K ni L proyectados.

**Decisión.**
- La aplicación no predice: el potencial de los años proyectados es el de los filtros sobre la proyección del FMI y se presenta como tal.
- **Gráficos de la vía C** (niveles, gap y sensibilidad a λ): la proyección se sombrea en gris con el rótulo «Proyección (no observado)», y el texto emergente añade «(proyección)» en esos años. La serie negra se llama «PIB observado y proyectado».
- **Tabla y «Usar este Y^P»:** toman el **último periodo observado**. El Y^P al final de la proyección aparece en una nota, solo como información.
- **Aviso** `projections` con los años proyectados y el periodo que usa la tabla.

**Implementación.** `engine/potential/api.py` (`route_c`): `projected`, `last_observed` y, por método, `proj_last_period` y `Y_P_proj_last`. `web/assets/js/ui/sections/potential.js`: `projShapes`, `projHover` y `projNote`. Test: `tests/test_bolivia_data.py::test_route_c_marks_projections_and_uses_last_observed`. Error 62 de `docs/errores_y_correcciones.md`.

**Efecto en Bolivia** (2025, desde 1990): «Usar» con el HP pasa de 331 997 (2031) a 328 344 (2025). La calibración de los países no cambia, porque ya usaba la serie sin proyecciones.

### D-35 · Importador general de datos con asistente (etapa 16, aprobada por el usuario, 8-dic-2026)
**Problema.**
- La importación por CSV (D-31) solo acepta el formato de la plantilla: coma como separador, punto decimal, la columna `periodo` (1995, 1995Q1, 1995-01) y los nombres de columna de la aplicación (`Y`, `pi`, `i`…), con las tasas en fracción.
- Los institutos de estadística y los bancos centrales (el INE y el BCB, en el caso de Bolivia) publican hojas Excel con filas de títulos y notas, meses escritos en español («ene-24», «Enero 2024»), a veces los periodos en columnas, nombres de serie largos, tasas en %, coma decimal y, a menudo, en el formato antiguo .xls.
- No se pueden añadir columnas a un país guardado: hay que reimportar el paquete completo.

**Decisión** (respuestas del usuario del 8-dic-2026).
- **Formatos:** CSV/TXT, .xlsx (openpyxl) y .xls (**xlrd**, nueva dependencia en `requirements.txt` y en `instalacion.md`).
- **Lectura** (`engine/countries/tabular.py`):
  - codificación (UTF-8 o Latin-1), separador (`,` `;` tabulador) y formato de los números (coma decimal, separador de miles);
  - elección de hoja;
  - detección del bloque de datos, saltando títulos y notas;
  - orientación: periodos en filas o en columnas (se traspone).
- **Periodos:** años, trimestres (2024Q1, 2024-T1, «I Trim. 2024», «1T2024»…), meses (2024-01, 01/2024, «ene-24», «Enero 2024», fechas de Excel). Los meses se agregan a trimestres con las reglas de D-33.
- **Correspondencia de columnas:** el asistente propone a qué columna del modelo corresponde cada serie (diccionario de palabras clave en español e inglés: PIB/GDP → Y, inflación → pi, tasa activa → i, pasiva → i_pasiva, tipo de cambio → S, exportaciones → X…) o «ignorar». El usuario la corrige.
- **Unidades:**
  - en %: se detecta y se divide entre 100;
  - índice de precios: transformación opcional a variación (interanual, o la tasa del periodo);
  - el usuario confirma siempre.
- **País guardado: fusión por periodo.** Las columnas importadas se añaden a la serie existente de la misma frecuencia, alineadas por periodo.
  - Un valor existente nunca se sobrescribe sin una elección expresa, columna por columna.
  - La vista previa muestra los periodos nuevos, los que coinciden y los conflictos.
  - Y no cambia salvo que se elija.
  - La validación de D-31 se aplica antes de guardar.
- **Procedencia:** cada columna importada queda anotada en la cabecera del CSV, con la fuente que escriba el usuario, el fichero, la hoja y la fecha.
- **Bolivia:** se le pueden añadir datos. `fetch_bolivia build --check` compara solo las columnas de la descarga automática e informa de las importadas. El preset «Bolivia 2025» no cambia salvo que se recalibre.
- **Seguridad:** el fichero subido es dato no confiable. Se lee en memoria, con límites de tamaño, filas y columnas, sin fórmulas (solo valores) y sin escribirlo en disco. Solo se guarda el CSV resultante.

**Lo que no hace:** no descarga del BCB ni del INE (el usuario sube los ficheros), no desestacionaliza (D-33) y no adivina sin confirmación.

**Implementación (16.1).** `engine/countries/tabular.py`:
- **Funciones:** `read_grid` (bytes → celdas de una hoja), `extract_table` (bloque de datos, con los periodos en filas) y `read_table`. `Table.summary()` da el resumen JSON para la API.
- **CSV/TXT:**
  - codificación: UTF-8 y, si falla, Windows-1252;
  - separador: el que da el mismo número de campos en más líneas;
  - decimal: se decide por la forma de los números (`1.234,5` frente a `1,234.5`);
  - `parse_number` admite miles, %, paréntesis contables, signo menos tipográfico y marcas de dato ausente (`n.d.`, `...`, `-`).
- **Excel:**
  - .xlsx con openpyxl (`read_only`, `data_only`: las fórmulas no se ejecutan) y .xls con xlrd;
  - el formato se reconoce por la firma del fichero, no por la extensión.
- **Bloque de datos:**
  - columna de periodos: la de más etiquetas con aspecto de periodo (`looks_like_period`, aproximado; la interpretación es de la 16.2);
  - filas de datos: las que tienen un periodo y algún número;
  - cabecera: la última fila con texto encima de los datos, que junta hasta dos filas más si la cabecera está partida;
  - títulos y notas: el texto de encima y de debajo.
- **Orientación:** si una fila tiene más periodos que la columna de periodos, la tabla se traspone.
- **Límites:** 8 MiB, 20 000 filas, 400 columnas y 60 hojas.
- **Ficheros reales:** los dos cuadros trimestrales del INE que dejó el usuario (`storage/fuentes/BOL/010201.xlsx` y `020201.xlsx`, copiados en `tests/fixtures/fuentes/`, con una versión .xls generada con xlwt) se leen tal cual: 175 filas (año como total anual más 4 trimestres, 1990–2024), títulos, la fila de unidades «(En miles de bolivianos)» y las notas. Son **a precios corrientes**, así que la 16.2 avisará si se propone una columna así como Y (el modelo usa el PIB real). Tests: `tests/test_tabular.py`.
- **Dónde guardar los originales:** `storage/fuentes/<ISO3>/`. Es una carpeta del usuario: la aplicación no la toca, no se vacía con la caché y no forma parte de los paquetes.

**Implementación (16.2).**
- **Periodos** (`engine/countries/periods.py`): `parse_label` y `interpret`.
  - Años, con marca opcional («2019(p)», «2019*»).
  - Trimestres: 2024Q1, 2024-T1, «I Trim. 2024», «1T2024», «Primer trimestre de 2024», «2024 IV»…
  - Meses: 2024-01, 01/2024, 2024M01, «ene-24», «Enero de 2024», «2024 diciembre», también con nombres en inglés. Los años de dos cifras se completan por cercanía.
  - Fechas: las de Excel o ISO pasan al mes. Si hay varias en un mismo mes (datos diarios), se promedian.
  - **Formato anidado** (INE): la fila del año, que es el total anual, se descarta y sus trimestres o meses toman el año de esa fila. La marca del año («(p)») pasa a sus subperiodos.
  - Admite el orden decreciente. Son error: mezclar frecuencias, los periodos repetidos, el desorden y los subperiodos sin año.
- **Correspondencia** (`engine/countries/mapping.py`):
  - `table_context` lee el título y las notas: precios corrientes o constantes, variación o variación acumulada, %, índice, desestacionalizado, escala (miles, millones) y año base.
  - `propose` aplica reglas por palabras clave, en español y en inglés y sin tildes, y da para cada serie el destino, el motivo, la confianza (alta, media o baja), la escala, la transformación y los avisos:
    - una tabla de **variaciones** no da niveles: Y, C, G, I, X e IM quedan sin destino, con aviso;
    - **a precios corrientes**: se propone, con confianza baja y un aviso;
    - **tasas en %** (por el título, el nombre o una mediana mayor que 1): escala 0,01;
    - un **índice de precios** se propone como `pi`, con la transformación «variación interanual»;
    - el PIB a precios básicos, los impuestos, la variación de existencias, el tipo de cambio real y los términos de intercambio se ignoran con motivo;
    - un destino ya usado no se repite.
  - `build_csv` aplica la correspondencia confirmada y devuelve el CSV de la aplicación:
    - escalas, transformaciones (interanual o respecto al periodo anterior) y orden creciente;
    - una tabla mensual sale ya agregada a trimestral (D-33);
    - cabecera con `importado_de`, `columnas_importadas` (origen, escala y transformación de cada columna), `marcas_de_origen` y la fuente y unidades que dé el usuario.
- **Estacionalidad:** el PIB nominal trimestral del INE (1990–2024, sin desestacionalizar) no avisaba con el criterio de D-33, porque daba R² 0,17 con p ≈ 1e-5. Se añade un criterio para series largas: con al menos 40 variaciones, avisa si R² ≥ 0,10 y p < 0,001 (`validate.is_seasonal`). La serie ajustada de Bolivia sigue sin avisar (p = 0,30). Error 63.
- **Tests:** `tests/test_import_mapping.py` y `test_seasonality_long_series_criterion`.
- **Ficheros del usuario** (8-dic-2026): `010102_constantes.xlsx` y `020102_constantes.xlsx` son la **variación acumulada** (%) a precios constantes, no niveles, y el importador lo detecta. Los niveles a precios constantes estarán probablemente en los cuadros 01.01.01 y 02.01.01 del INE (base 1990).

**Implementación (16.3).** `engine/countries/merge.py`.
- **Modo por defecto** (respuesta del usuario del 8-dic-2026): **rellenar huecos**. Lo existente no se toca y lo importado solo entra en celdas vacías: periodos nuevos o columnas nuevas. Por columna se puede elegir también **reemplazar**, **empalmar** o **no importar**, o guardar todo como **serie aparte**.
  - **Empalmar:** solo para columnas de niveles. Reescala lo importado con el cociente existente/importado y rellena los huecos (retropolación por tasas de variación). Primero era la mediana del cociente de todos los periodos comunes; desde el error 65 es el del primer año común, en la unión.
- **`preview`:** por columna, da las celdas nuevas, el solapamiento, los valores que difieren, el cociente de niveles y los periodos nuevos. Avisa si los niveles difieren más de un 2 % en el solapamiento (otra base, escala o desestacionalización) y sugiere empalmar o serie aparte. También avisa si quedaría un hueco de periodos y rechaza mezclar frecuencias.
- **Las celdas existentes se conservan como texto, sin reescribirlas:** las tres series de Bolivia salen idénticas byte a byte (test).
- **Cabecera:** cada importación añade `# importado_N: col=…; periodos=…; modo=…; origen=…; fecha=…`, con los periodos en tramos (`1990Q1..2016Q4`).
- **`strip_imports`** quita lo importado (celdas, columnas nuevas, filas que quedan vacías y líneas de cabecera). Lo que se reemplazó no se puede restaurar.
- **`reapply_imports`** lo vuelve a poner sobre una serie regenerada.
- **Bolivia** (`engine/tools/fetch_bolivia.py`):
  - `build --check` compara después de quitar lo importado y lo lista: «al día (con datos importados: pi 2016Q1..2026Q4 [fill])». Si se reemplazaron valores de la descarga, dice «DESACTUALIZADO».
  - `build` vuelve a aplicar lo importado sobre las series regeneradas: ya no se pierde.
- **Ejemplo con el INE en base 1990:** su PIB 2017–2024 está en otra base y sin desestacionalizar, frente a la Y de Bolivia (base 2017, ajustada). El cociente de niveles sale lejos de 1 y la vista previa lo avisa; lo prudente es guardarlo como serie aparte.
- **Tests:** `tests/test_import_merge.py`.

**Implementación (16.4).** API y asistente.
- **API** (`engine/countries/import_data.py`, registrada en `api.py`; plazos en `web/api/countries.php`): acciones sin estado `import_inspect` (lee el fichero en base64 y devuelve la tabla, los periodos y la propuesta de columnas), `import_preview` (construye el CSV con la correspondencia confirmada y lo compara con la serie de destino) e `import_apply` (fusiona y valida). Sobre un país guardado, `import_apply` crea un borrador (`extra.import.from_saved`) que se guarda con `save` y `replace`; nunca escribe en el paquete sin «Guardar». Sobre un borrador del asistente (`token`), lo actualiza y devuelve el borrador nuevo.
- **Serie de destino por defecto:** la serie del país con la misma frecuencia (sin contar `*proyecciones*`), o una serie nueva si no la hay.
- **Interfaz** (`web/assets/js/ui/import_data.js`): diálogo de 4 pasos (Fichero, Columnas, Vista previa, Verificación). Se abre con «Importar datos…» en «Gestionar países» o con «Importar de un Excel o CSV de otra fuente…» en el paso 2 del asistente; en el segundo caso termina con «Volver al asistente». «Cancelar» descarta el borrador creado.
- **Niveles distintos:** si el cociente de niveles en el solapamiento se aleja más de un 2 % de 1, el modo propuesto para esa columna es **no importar** en lugar de rellenar. Con el PIB del INE a precios corrientes (miles de Bs) frente a la Y de Bolivia, el cociente es 0,0011. El usuario debe elegir «empalmar» o una serie aparte a propósito.
- **Tests:** `tests/test_import_api.py` y el recorrido del importador en `web/tests/countries_test.html` (CSV con «;», coma decimal y «2017T1» que se fusiona en el borrador de ZZT).

**Implementación (16.5).** Pruebas y manuales.
- **Manuales:** «Importar datos de otras fuentes» en §8 de `manual.md` (formatos, los cuatro pasos, modos de fusión, procedencia) y dos filas en «Problemas frecuentes». En T13 de `manual_test.md`, recorrido con los cuadros 02.02.01 y 02.01.02 del INE, un CSV mensual del IPC en español y la entrada desde el asistente, con los valores esperados.
- **Error 64:** al preparar el recorrido, una columna «Inflación interanual (%)» bajo el título «Índice de precios al consumidor» se tomaba por un índice. Ahora el nombre de la columna manda sobre el título. Test: `test_proposal_rate_column_under_index_title`.

**Corrección (error 65, 9-dic-2026).** El empalme usaba la mediana del cociente existente/importado de todo el solapamiento. Con dos bases que crecen distinto (base 1990 y base 2017 de Bolivia: el cociente baja de 0,006864 en 2017 a 0,006522 en 2024), eso dejaba un salto de nivel de un 2 % en la unión. Ahora el factor es el cociente de las sumas del **primer año común** (4 trimestres, 12 meses o 1 año) para los periodos anteriores, y del último año común para los posteriores (`merge.splice_factors`). Es el método del INE y del Banco Mundial, y conserva la tasa de variación de lo importado hasta la unión. La vista previa muestra el factor («Empalme en la unión: × …»).

### D-36 · Serie trimestral de Bolivia desde 1990 (9-dic-2026, aprobada por el usuario)

**Problema.** La trimestral de Bolivia empezaba en 2017T1, porque el INE publica el año de referencia 2017 solo desde ese año (D-24). Con 34 trimestres es corta para los filtros y el Kalman (avisos `short_sample` y `kalman_short`). El usuario descargó a mano el cuadro **01.01.01** del INE: PIB a precios constantes por actividad económica según trimestre, 1990–2024, en miles de Bs de 1990.

**Análisis.**
- El PIB anual del Banco Mundial para 1990–2016 es **exactamente** esta serie de base 1990 reescalada con el cociente de 2017 (0,006864): los crecimientos coinciden al 0,0 %.
- Las dos bases no crecen igual después de 2017. En 2020, −8,7 % en base 1990 y −12,7 % en base 2017; en 2024, +0,7 % y −1,1 %. El cociente cae un 5 % entre 2017 y 2024.
- El cuadro está sin desestacionalizar: el trimestre explica el 75 % de sus variaciones.

**Decisión.** Hay dos maneras de usarlo. (a) Por la descarga automática, retropolando `Y_nsa` y desestacionalizando todo el periodo. (b) Con el importador, empalmando solo en `Y_nsa`. Se elige la (a): empalmar la serie sin ajustar en la Y desestacionalizada mezclaría estacionalidades.
- **Retropolación** (`fetch_bolivia.retropolate`): `Y_nsa` de 1990T1–2016T4 = base 1990 × cociente de las sumas de 2017 entre las dos bases (0,00686390032). Desde 2017 manda la base 2017, que no cambia ni un byte. La suma de los trimestres de 1990–2016 coincide con el PIB anual del WDI (diferencia relativa 3e-8, test).
- **Desestacionalización:** el mismo STL robusto sobre ln Y, ahora sobre 1990–2025. Con más historia, el factor estacional cambia: la Y ajustada de 2017–2025 se mueve hasta un 2,3 % (sobre todo los cuartos trimestres). No queda estacionalidad residual (R² 0,04, p = 0,14).
- **Fuente manual:** el cuadro no tiene URL fija. `download` lo copia desde `storage/fuentes/BOL/`, donde lo reconoce por su título (`find_ine1990`: «precios constantes», «trimestre», no «variación», con una fila «PIB a precios de mercado»). Lo anota en `manifest.json` con su SHA-256 como `ine/G_01.01.01_base1990.xlsx`. La copia congelada `tests/fixtures/bolivia_raw/2026-12-06/` lo incluye. Sin ese fichero, `build` genera la serie de 2017 exactamente como antes (test).
- **Cabecera del CSV:** título, fuente y una línea `# empalme:` con el factor; `country.json` añade la fuente.
- **Verificación:** `build` rehace ahora `validation.json` con las series nuevas; antes conservaba el informe viejo. Bolivia pasa de 3 avisos a 1 (2020T2–T3).
- **Calibración:** no cambia, porque Y^P y los parámetros salen de la serie anual (`calibrate_bolivia --check`: al día).
- **Tests:** `test_quarterly_retropolated_with_base_1990` y `test_find_ine1990_by_title` en `tests/test_bolivia_data.py`. Las pruebas de fusión siguen usando la serie de 2017 (`tests/fixtures/fuentes/bol_trimestral_2017_2025.csv`).
- **Pendiente:** el cuadro 02.01.01 (por tipo de gasto, a precios constantes) añadiría C, G, I, X e IM trimestrales con el mismo método.
