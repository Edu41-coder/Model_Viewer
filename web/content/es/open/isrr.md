# IS / RR — economía abierta (Fig. 5)

**Qué muestra.** Para cada escenario se dibujan dos rectas en el plano (brecha de producto, tasa real): la **IS**, que resume la demanda, y la **RR**, que resume la política monetaria. El punto marcado es el equilibrio, donde ambas se cortan.

## Ecuaciones

**IS abierta (28)**, que es la (24) despejada para $r$. Se usa el signo corregido de $im_{cyc}$ (D-15):
$$r_t=\bar r+\frac{k\,gap_t-\left[fp_t+\eta_{nx}\,efp_t+\tilde\eta_{nx}\ln TT_t\right]}{D}$$
con:
- $k=1-(1-\sigma_{cyc})(1-\tau)+im_{cyc}$;
- $D=\varphi_{Ir}-\eta_{nx}<0$;
- $fp_t=gp_t-(1-\sigma_{cyc})\,tp_t$ (impulso fiscal);
- $\eta_{nx}=\eta_x-\eta_{im}$ y $\tilde\eta_{nx}=\eta_x(1-\nu)+\eta_{im}\nu$.

**RR abierta (27).** Se obtiene combinando la regla de Taylor (25), la curva de Phillips (26) y $r=i-\pi$:
$$r_t=\bar r+b_{RR\pi}(\pi^e-\pi^*)+b_{RRgap}\,gap_t-b_{RRss}\,ss_t+b_{RRefp}\,efp_t+r^{DISC}_t$$
con:
- $b_{RRgap}=(\beta_\pi-1)/\eta+\beta_{gap}$;
- $b_{RRss}=(\beta_\pi-1)/\eta$;
- $b_{RRefp}=(\beta_\pi-1)\theta+\beta_{efp}$.

**Equilibrio (29):** $gap^{eq}=\text{(suma de impulsos)}/den$, con $den=k/D-b_{RRgap}$, que debe ser negativo.

## Intuición

- **La IS tiene pendiente negativa.** Una tasa real más alta reduce la inversión ($\varphi_{Ir}<0$) y además aprecia el tipo de cambio real, porque $q=efp+\bar r-r$; eso reduce las exportaciones netas. En la economía abierta se suman los dos canales: el de la tasa de interés y el cambiario.
- **La RR tiene pendiente positiva.** Si sube el gap, sube la inflación (Phillips). El banco central sube la tasa nominal más que la inflación ($\beta_\pi>1$, principio de Taylor), así que la tasa real sube. Además, responde directamente al gap ($\beta_{gap}$).

## Qué desplaza cada curva

| Cambio | Curva | Efecto |
|---|---|---|
| $gp\uparrow$ o $tp\downarrow$ (más $fp$) | IS | hacia la derecha |
| $\ln TT\downarrow$ (peores términos de intercambio) | IS | hacia la izquierda: es el escenario alt(i) del paper |
| $efp\uparrow$ | IS y RR | la IS va a la derecha (la depreciación impulsa las exportaciones netas) y la RR sube (el banco central defiende la moneda y aumenta la inflación importada) |
| $ss\uparrow$ (shock de oferta favorable) | RR | hacia abajo |
| $\pi^e-\pi^*\uparrow$ | RR | hacia arriba |
| $r^{DISC}<0$ (relajación) | RR | hacia abajo |
| $\beta_\pi$, $\beta_{gap}$, $\eta$ | RR | cambian su pendiente |
| $\varphi_{Ir}$, $\eta_x$, $\eta_{im}$, $im_{cyc}$, $\sigma_{cyc}$, $\tau$ | IS | cambian su pendiente |

**Desplazamiento frente a movimiento a lo largo.** Si se desplaza una curva, el equilibrio se mueve **a lo largo de la otra**. Por ejemplo, una expansión fiscal desplaza la IS a la derecha y la economía sube por la RR: más gap y mayor tasa real.

## En el paper

- alt(i), $\ln TT=-4\%$: gap −0,55 % y $r$ = 1,3 %.
- alt(ii), además $efp=4\%$: gap −1,5 % y $r$ = 4,3 %.

## Con tipo de cambio fijo

No hay regla de Taylor. La RR se sustituye por la **paridad** con tipo nominal fijo (D-06):
$$r_t=\bar r+(1-\theta)\,efp_t-\tfrac1\eta(gap_t-ss_t)$$
Esta recta tiene pendiente negativa: con más gap hay más inflación y, como la tasa nominal está fijada desde fuera, la tasa real baja. La IS incorpora $q=-\frac1\eta(gap-ss)-\theta\,efp$.
