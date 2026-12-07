# Especificación del modelo

Notación de Tanner (2017). Los números entre paréntesis son las ecuaciones del paper, y `D-xx` remite a `docs/decisions.md`.
Todo se expresa en fracciones decimales (D-08). Los nombres en `monoespaciado` son los del código y de `engine/calibrations/symbols.json`.

Coeficientes compuestos comunes:

| Símbolo | Definición | Código |
|---|---|---|
| $mpc$ | $1-\sigma_{cyc}$ | `mpc` |
| $\tilde\sigma_{cyc}$ | $1-(1-\sigma_{cyc})(1-\tau)$ (multiplicador cerrado $=1/\tilde\sigma_{cyc}$) | `sig_tilde_cyc` |
| $fp_t$ | $gp_t-(1-\sigma_{cyc})\,tp_t$ (impulso fiscal) | `fp` |
| $b_{RR\pi}$ | $\beta_\pi$ | `b_RRpi` |
| $b_{RRgap}$ | $(\beta_\pi-1)/\eta+\beta_{gap}$ | `b_RRgap` |
| $b_{RRss}$ | $(\beta_\pi-1)/\eta$ | `b_RRss` |
| $b_{RRefp}$ | $(\beta_\pi-1)\theta+\beta_{efp}$ (en el paper, $\beta_{efp}=1$) | `b_RRefp` |
| $\pi^e$ | $\pi^*+(\pi^e-\pi^*)$; el shock es `pie_gap` | `pi_e` |

---

## 1. Economía cerrada (Partes II–III)

**Demanda** (6b, 7, 3), en niveles:
$$C_t = Y^P\big[(1-\tilde\sigma) + (1-\sigma_{cyc})\{(1-\tau)\,gap_t - tp_t\}\big]$$
$$I_t = Y^P\big[\psi + \varphi_{Ir}(r_t-\bar r)\big],\qquad G_t = Y^P\big[\gamma + gp_t\big]$$
con $1-\tilde\sigma = 1-\psi-\tau$ (42), $\gamma=\tau$ y $gap_t = Y_t/Y^P-1$.

**IS** (9): $gap_t = \dfrac{\varphi_{Ir}(r_t-\bar r)+fp_t}{\tilde\sigma_{cyc}}$. Invertida (12): $r_t = \bar r + \dfrac{gap_t\,\tilde\sigma_{cyc} - fp_t}{\varphi_{Ir}}$.

**Taylor** (10): $i_t = \bar r + \pi^e + \beta_\pi(\pi_t-\pi^*) + \beta_{gap}\,gap_t + r^{DISC}_t$.

**Phillips** (11): $\pi_t = \pi^e + \frac{1}{\eta}(gap_t-ss_t)$.

**RR** (13): $r_t = \bar r + b_{RR\pi}(\pi^e-\pi^*) + b_{RRgap}\,gap_t - b_{RRss}\,ss_t + r^{DISC}_t$.

**Equilibrio** (14), con $den_C = \tilde\sigma_{cyc}/\varphi_{Ir} - b_{RRgap}$:
$$gap^{eq} = \frac{b_{RR\pi}(\pi^e-\pi^*) - b_{RRss}\,ss + fp/\varphi_{Ir} + r^{DISC}}{den_C}$$
Se descompone en los componentes (a)–(d) de la Fig. 1: expectativas, oferta (que se resta), fiscal y monetario discrecional.
Después: $r^{eq}$ por (13), $\pi^{eq}$ por (11) y $i^{eq}=r^{eq}+\pi^{eq}$.

**Descomposición por demanda** (Fig. 2), en % de $Y^P$:
- $C$: $mpc\,[(1-\tau)gap - tp]$
- $I$: $\varphi_{Ir}(r-\bar r)$
- $G$: $gp$

La suma es igual al gap.

**Coherencia** (nota 6):
- tasa real: $b_{RRgap}/den_C + 1 > 0$;
- tasa nominal: $\frac{\beta_\pi}{\eta\,den_C}+\frac{\beta_{gap}}{den_C}+1>0$.

---

## 2. Economía abierta — tipo de cambio flexible (Parte IV)

**Externo:**
- $efp_t = (r^{EXT}_t-\bar r^{EXT}) + (rp_t-\overline{rp})$;
- $\ln TT_t = \ln P^X_t - \ln P^{IM}_t$;
- $\bar r = \bar r^{EXT}+\overline{rp}$.

**Tipo de cambio real** (paridad, p. 19; D-04): $q_t = efp_t + \bar r - r_t$.

**Precios relativos** (22', 23'):
- $rpx_t = q_t + (1-\nu)\ln TT_t$;
- $rpim_t = q_t - \nu\ln TT_t$.

**Comercio** (16, 18; D-03):
- $X_t = Y^P[x + \eta_x\,rpx_t]$;
- $IM_t = Y^P[im + im_{cyc}\,gap_t + \eta_{im}\,rpim_t]$.

**Coeficientes compuestos:**
- $\eta_{nx}=\eta_x-\eta_{im}$;
- $\tilde\eta_{nx}=\eta_x(1-\nu)+\eta_{im}\nu$;
- $D = \varphi_{Ir}-\eta_{nx}$;
- $k = 1-(1-\sigma_{cyc})(1-\tau)+im_{cyc}$ (D-15).

**IS abierta** (24, corregida por D-15):
$$gap_t = \frac{D(r_t-\bar r) + fp_t + \eta_{nx}\,efp_t + \tilde\eta_{nx}\ln TT_t}{k}$$
Invertida (28): $r_t = \bar r + \dfrac{k\,gap_t - [fp_t+\eta_{nx}efp_t+\tilde\eta_{nx}\ln TT_t]}{D}$.

**Taylor abierta** (25): $i_t = \bar r + \pi^e + \beta_\pi(\pi_t-\pi^*) + \beta_{gap}gap_t + \beta_{efp}\,efp_t + r^{DISC}_t$.

**Phillips abierta** (26): $\pi_t = \pi^e + \frac1\eta(gap_t-ss_t) + \theta\,efp_t$.

**RR abierta** (27): $r_t = \bar r + b_{RR\pi}(\pi^e-\pi^*) + b_{RRgap}gap_t - b_{RRss}ss_t + b_{RRefp}efp_t + r^{DISC}_t$.

**Equilibrio** (29), con $den = k/D - b_{RRgap}$ (que debe ser $<0$):
$$gap^{eq} = \frac{b_{RR\pi}(\pi^e-\pi^*) - b_{RRss}ss + efp\Big[b_{RRefp}+\frac{\eta_{nx}}{D}\Big] + \frac{fp+\tilde\eta_{nx}\ln TT}{D} + r^{DISC}}{den}$$

**Componentes de la Fig. 4:**

| Componente | Fórmula |
|---|---|
| (a) Expectativas | $b_{RR\pi}(\pi^e-\pi^*)/den$ |
| (b) Oferta (se resta) | $b_{RRss}ss/den$ |
| (c) Fiscal | $(fp/D)/den$ |
| (d) Monetario discrecional | $r^{DISC}/den$ |
| (e) Presiones financieras externas | $efp\,[b_{RRefp}+\eta_{nx}/D]/den$, dividido en un canal doméstico $b_{RRefp}\,efp/den$ y uno cambiario $(\eta_{nx}/D)\,efp/den$ |
| (f) Términos de intercambio | $(\tilde\eta_{nx}\ln TT/D)/den$ |

**Resto de variables endógenas:**
- $r^{eq}$ por (27), $\pi^{eq}$ por (26) e $i^{eq}=r^{eq}+\pi^{eq}$;
- $q^{eq}=efp+\bar r-r^{eq}$, y a partir de él $rpx$ y $rpim$;
- índice del tipo de cambio real: $100(1+q)$.

**Balanza comercial** (30): $nx^{eq} = x-im+\eta_{nx}q^{eq}+\tilde\eta_{nx}\ln TT - im_{cyc}gap^{eq}$.

**Niveles:**
- $C$, $I$ y $G$ como en §1;
- $X$ e $IM$ como arriba;
- se verifica $Y=C+I+G+X-IM$.

**Descomposición por demanda** (Fig. 6):
- $C$: $mpc[(1-\tau)gap-tp]$
- $I$: $\varphi_{Ir}(r-\bar r)$
- $G$: $gp$
- $X$: $\eta_x\,rpx$
- $IM$: $im_{cyc}gap+\eta_{im}rpim$

**Política monetaria y balanza** (31–35):
- $r^{eq}-\bar r = [b_{RRgap}/den+1]\,r^{DISC}$;
- $q^{eq} = -[b_{RRgap}/den+1]\,r^{DISC}$.

**Condición EML** (D-10): $\eta_{nx}[b_{RRgap}/den+1] + im_{cyc}/den > 0$.

**Avisos** (D-09):
- $den<0$;
- $D<0$;
- $|\eta_{nx}/D|<1$;
- coherencia: $b_{RRgap}/den+1>0$ (real) y $\frac{\beta_\pi}{\eta\,den}+\frac{\beta_{gap}}{den}+1>0$ (nominal);
- EML;
- $0<\sigma_{cyc}<1$, $\eta_{im}<0<\eta_x$, $im_{cyc}\ge0$;
- identidad de largo plazo: $c+\psi+\gamma+x-im=1$ (D-12).

---

## 3. Economía abierta — tipo de cambio fijo (hoja de Tanner; D-06)

Con un tipo de cambio nominal fijo:
- la tasa nominal la fija la paridad: $i_t = \bar r + \bar\pi^{EXT} + \pi^{EXT}_{gap} + efp_t$;
- **no hay regla de Taylor**: $\beta_\pi$, $\beta_{gap}$, $\beta_{efp}$ y $r^{DISC}$ quedan inactivos en este modo;
- las expectativas se anclan en la inflación externa.

**Ecuaciones:**
- Phillips: $\pi_t = \bar\pi^{EXT}+\pi^{EXT}_{gap} + \frac1\eta(gap_t-ss_t) + \theta\,efp_t$
- Tipo de cambio real: $q_t = (\bar\pi^{EXT}+\pi^{EXT}_{gap}) - \pi_t = -\frac1\eta(gap_t-ss_t) - \theta\,efp_t$
- Tasa real: $r_t - \bar r = i_t-\pi_t-\bar r = (1-\theta)efp_t - \frac1\eta(gap_t-ss_t)$
- Comercio: $rpx$, $rpim$, $X$, $IM$ como en §2.
- IS: $k\,gap = \varphi_{Ir}(r-\bar r) + fp + \eta_{nx}q + \tilde\eta_{nx}\ln TT$

**Equilibrio:**
$$gap^{eq} = \frac{[\varphi_{Ir}(1-\theta)-\eta_{nx}\theta]\,efp + fp + \tilde\eta_{nx}\ln TT + \frac{\varphi_{Ir}+\eta_{nx}}{\eta}ss}{k + \frac{\varphi_{Ir}+\eta_{nx}}{\eta}}$$

$\pi^{EXT}_{gap}$ no tiene efectos reales: solo desplaza $\pi$ e $i$.

**Comprobación con la hoja:** con $\theta=0$ coincide con las celdas J86 y R56. Equivale a dividir numerador y denominador por $\varphi_{Ir}$: el denominador es $J86 = k/\varphi_{Ir} + \frac{\varphi_{Ir}+\eta_{nx}}{\eta\varphi_{Ir}}$.

---

## 4. Estado estacionario (Parte V)

**Cerrada** (36–42):
- $K^{SS} = L\left[\frac{\rho+\delta}{(1-\tau)\alpha A}\right]^{1/(\alpha-1)}$
- $Y^{SS}=A(K^{SS})^\alpha L^{1-\alpha}$
- $\psi=\delta K^{SS}/Y^{SS}$
- $1-\tilde\sigma = 1-\psi-\tau$
- $mpk^{SS}-\delta$: neto de impuestos es igual a $\rho$ (38).

**Abierta** (43–52), con $B = A_N L_N^{1-\alpha} + P_X A_X L_X^{1-\alpha}$ y $L_X = L-L_N$:
- $K^{SS} = \left[\frac{\bar r+\delta}{\alpha(1-\tau)B}\right]^{1/(\alpha-1)}$ (45)
- $Y^{SS} = (K^{SS})^\alpha B$ (46)
- $x = \frac{P_X A_X L_X^{1-\alpha}}{B}$ (49)
- $\psi=\delta K^{SS}/Y^{SS}$ (51)
- $\gamma=\tau$
- $nx = 1-c-\psi-\gamma$ (D-12), $im = x-nx$, $z=-nx$

**Modo del empleo sectorial** (D-11, D-17):
- **igualación salarial** (47b–c), modo por defecto: $L_N/L_X = (P_XA_X/A_N)^{-1/\alpha}$, $\omega = L_N/L$.
  - Los presets usan la calibración coherente (D-17), que conserva $Y^P$, $x$, $\psi$ y $K/Y$.
  - Con salarios iguales, $x = L_X/L = 1-\omega$.
- **exógeno** ($L_N$ dado): reproduce las hojas con los valores de `sheet_long_run`.

Salarios (47a):
- $w_N=(1-\alpha)A_N K^\alpha L_N^{-\alpha}$;
- $w_X=(1-\alpha)P_XA_X K^\alpha L_X^{-\alpha}$.

Se muestra el cociente $w_X/w_N$ y se avisa si $\neq 1$ en el modo exógeno.

Botón "Usar este $Y^P$": copia $Y^{SS}$ (y, si se pide, $\psi$, $x$, $im$) a las secciones 1–3.

---

## 5. Dinámica / Macronia (apéndice y hoja ampliada) — `engine/model/expanded.py`, `dynamic.py`

Un único motor ampliado contiene al del paper (§2) como caso particular cuando las extensiones valen 0 (D-19).

**Notación:**
- $u=r-\bar r$;
- spread $sp=sp_0+sp_{gap}\,gap+sp_r\,u+sp_{efp}\,efp$;
- tasa de crédito $r^{cm}=r+sp$;
- $v=r^{cm}-\bar r-sp_0=(1+sp_r)u+sp_{gap}\,gap+sp_{efp}\,efp$;
- demanda interna autónoma $dd=fp+d_C+d_I$.

**Demanda** (% de $Y^P$):
- $C$: $mpc[(1-\tau_{cyc})gap-tp]+\varphi_{Cr}v+d_C$
- $I$: $\varphi_{Icyc}gap+\varphi_{Ir}v+d_I$ (A2)
- $G$: $g_{cyc}gap+gp$
- $X$ e $IM$: como en §2

**IS:** $J98\cdot gap = J101\cdot v + J106\cdot efp + \tilde\eta_{nx}\ln TT + dd$, con
- $J98 = 1-mpc(1-\tau_{cyc})-\varphi_{Icyc}-g_{cyc}+im_{cyc}-\eta_{nx}sp_{gap}/(1+sp_r)$
- $J101=\varphi_{Cr}+\varphi_{Ir}-\eta_{nx}/(1+sp_r)$
- $J106=\eta_{nx}(1+sp_{efp}/(1+sp_r))$

En el paper: $J98=k$ y $J101=D$; con $\varphi_{Icyc}$ se obtiene (A3), corregida por D-02 y D-15.

**Regla de Taylor con suavizado** (A4): $i_t=\rho\,i_{t-1}+(1-\rho)[\bar r+\pi^e+\beta_\pi(\pi_t-\pi^*)+\beta_{gap}gap_t+\beta_{efp}efp_t]+r^{DISC}_t$.

**RR** (A5b, corregida por D-16): $u=\tilde b_{RR\pi}(\pi^e-\pi^*)+\tilde b_{RRgap}gap-\tilde b_{RRss}ss+\tilde b_{RRefp}efp+r^{DISC}+\rho(i_{t-1}-\pi^e-\bar r)$, con
- $\tilde b_{RR\pi}=(1-\rho)b_{RR\pi}$
- $\tilde b_{RRgap}=(1-\rho)b_{RRgap}-\rho/\eta$
- $\tilde b_{RRss}=(1-\rho)b_{RRss}-\rho/\eta$
- $\tilde b_{RRefp}=(1-\rho)b_{RRefp}-\rho\theta$

**Equilibrio** (A6 generalizada), con $J103=(1+sp_r)\tilde b_{RRgap}+sp_{gap}$ y $J95=J98/J101-J103<0$:
$$gap=\frac{(1+sp_r)[\tilde b_{RR\pi}(\pi^e-\pi^*)-\tilde b_{RRss}ss+r^{DISC}+\rho(i_{t-1}-\pi^e-\bar r)] + [(1+sp_r)\tilde b_{RRefp}+sp_{efp}]efp + \frac{J106\,efp+\tilde\eta_{nx}\ln TT+dd}{J101}}{J95}$$

Componentes: expectativas, oferta, fiscal, demanda privada, monetario, suavizado, efp (canal doméstico y cambiario) y términos de intercambio.
Respuestas a $r^{DISC}$:
- $\partial gap=(1+sp_r)/J95$
- $\partial u=\tilde b_{RRgap}\partial gap+1$
- $\partial i=\partial u+\partial gap/\eta$
- EML: $\eta_{nx}\partial u+im_{cyc}\partial gap$

**Simulación** (`dynamic.simulate`): $t=0..T-1$, con $i_{-1}=\bar r+\pi^*$ y $i_{t-1}$ tomado del periodo anterior.
- Perfiles de shock: `impulse`, `temporary`, `permanent`, `ar1`.
- Raíz de la dinámica: $\lambda=\rho\,\partial i/\partial r^{DISC}$, con avisos de oscilación o explosividad (D-20).

**No implementado** (D-19): shock de cuenta de capital, balanza de pagos y métricas de riesgo de la hoja.

---

## 6. PIB potencial (sección 5) — `engine/potential/`

Se calcula en Python bajo demanda: `engine.cli potential`, `engine/potential/api.py` y `web/api/potential.php`.

**Vía A — estructural** (`structural.py`): $Y^P=Y^{SS}$ de §4 (ec. 40 en la cerrada; ec. 46 en la abierta). Incluye:
- un barrido de $Y^P$ frente a cada parámetro profundo;
- las elasticidades $\partial\ln Y^P/\partial\ln x$. Con $K$ endógeno, la de $L$ es 1.

**Vía B — inversión del modelo** (`inversion.py`; D-21). Con los datos de un periodo (Y, π, πᵉ, i, efp, ln TT, ss, gp, tp, r^DISC, π^EXT, i_{t−1}):
- **Phillips:** $gap=\eta(\pi-\pi^e-\theta\,efp)+ss$ (con tipo fijo, $\pi^e\to\pi^{EXT}$);
- **Taylor:** $gap=\dfrac{\frac{i-\rho\,i_{t-1}-r^{DISC}}{1-\rho}-\bar r-\pi^e-\beta_\pi(\pi-\pi^*)-\beta_{efp}efp}{\beta_{gap}}$ (no existe con tipo fijo);
- **IS:** el $gap$ que cumple $gap=C+I+G+NX$ con $r=i-\pi$ observado; $q=efp-(r-\bar r)$ en flexible y $q=\pi^{EXT}-\pi$ en fijo.

Para cada vía, $Y^P=Y/(1+gap)$. Se informa de la media, la mediana, el rango y la desviación típica, y se propone la mediana.

**Vía C — estadística** (`filters.py`, `production_function.py`, `kalman.py`; D-22, D-23):
- **HP** sobre $\ln Y$: $(I+\lambda D'D)\tau=\ln Y$, con $\lambda$ = 100 (anual) o 1600 (trimestral), editable. Incluye una sensibilidad a $\lambda$.
- **Tendencia** lineal ($Y$) o log-lineal ($\ln Y$) por MCO, con ruptura opcional de nivel, de pendiente o de ambas.
- **Cobb-Douglas:** $\ln A=\ln Y-\alpha\ln K-(1-\alpha)\ln L$ y $Y^P=e^{HP(\ln A)}K^\alpha e^{(1-\alpha)HP(\ln L)}$. Incluye las contribuciones al crecimiento potencial.
- **Kalman (UC + Phillips):** $y=y^*+c$, $y^*_t=y^*_{t-1}+g_{t-1}+\varepsilon^*$, $g_t=g_{t-1}+\varepsilon^g$, $c\sim AR(2)$ y $\pi-\pi^e=\kappa c+\varepsilon^\pi$, con $\sigma_g=\sigma_c/\sqrt\lambda$.

En todas las vías: $gap=Y/Y^P-1$. El "Y^P para los modelos" es el nivel anual del último periodo (D-21).

**Formato de datos** (`data.py`): CSV con cabecera `# clave: valor` (titulo, fuente, fecha_descarga, frecuencia, sintetico, rupturas, unidades) y la columna `periodo` (`1995` o `1995Q1`). Columnas reconocidas:
- PIB e inflación: `Y`, `pi`, `pi_e`, `pi_ext`;
- tasas y precios externos: `i`, `efp`, `ln_tt`;
- shocks: `ss`, `gp`, `tp`;
- factores de producción: `K`, `I`, `L`, `L_pot`;
- otras: `S` (tipo de cambio nominal) y, solo en los sintéticos, `Y_P_true` y `gap_true`.
