# IS / RR — economía cerrada (Fig. 2)

**Qué muestra.** Para cada escenario, la curva IS (demanda) y la curva RR (política monetaria) en el plano (brecha de producto, tasa real). El punto marcado es el equilibrio.

## Ecuaciones

**IS invertida (12)**, a partir de (9):
$$r_t=\bar r+\frac{gap_t\,\tilde\sigma_{cyc}-fp_t}{\varphi_{Ir}}$$
con $\tilde\sigma_{cyc}=1-(1-\sigma_{cyc})(1-\tau)$ y $fp_t=gp_t-(1-\sigma_{cyc})tp_t$. El multiplicador keynesiano es $1/\tilde\sigma_{cyc}$.

**RR (13)**, que combina la regla de Taylor (10), la curva de Phillips (11) y $r=i-\pi$:
$$r_t=\bar r+b_{RR\pi}(\pi^e-\pi^*)+b_{RRgap}\,gap_t-b_{RRss}\,ss_t+r^{DISC}_t$$
con $b_{RRgap}=(\beta_\pi-1)/\eta+\beta_{gap}$ y $b_{RRss}=(\beta_\pi-1)/\eta$.

**Equilibrio (14),** con $den_C=\tilde\sigma_{cyc}/\varphi_{Ir}-b_{RRgap}<0$:
$$gap^{eq}=\frac{b_{RR\pi}(\pi^e-\pi^*)-b_{RRss}\,ss+fp/\varphi_{Ir}+r^{DISC}}{den_C}$$

## Intuición

- **IS:** con una tasa real más alta se invierte menos. La pendiente de la IS es $\tilde\sigma_{cyc}/\varphi_{Ir}$: cuanto más sensible es la inversión ($|\varphi_{Ir}|$ grande), más plana es la IS.
- **RR:** con más actividad hay más inflación. El banco central sube la tasa nominal más que la inflación ($\beta_\pi>1$), y así sube la tasa real.

## Qué desplaza cada curva

| Cambio | Curva | Efecto |
|---|---|---|
| $gp\uparrow$ o $tp\downarrow$ | IS | hacia la derecha |
| $r^{DISC}<0$ | RR | hacia abajo |
| $\pi^e-\pi^*\uparrow$ | RR | hacia arriba |
| $ss\uparrow$ (oferta favorable) | RR | hacia abajo |
| $\sigma_{cyc}$, $\tau$, $\varphi_{Ir}$ | IS | cambian su pendiente |
| $\beta_\pi$, $\beta_{gap}$, $\eta$ | RR | cambian su pendiente |

Cuando se desplaza una curva, la economía se mueve **a lo largo de la otra**.

## En el paper

- alt(i), $gp=1\%$: gap 0,7 %, $\pi$ 4,0 % y $r$ 2,8 %. La IS se desplaza y la economía sube por la RR.
- alt(ii), además $r^{DISC}=-1\%$: gap 1,1 %, $\pi$ 4,6 % y $r$ 2,3 %. La RR también baja.
