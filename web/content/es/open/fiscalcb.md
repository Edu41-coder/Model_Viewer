# Cuentas fiscales y banco central

**Qué muestra.** Las cuentas del gobierno y el balance del banco central de cada escenario, según el modo A de la hoja *Fiscal and CB Dashboard* (filas 3–77).

## Ecuaciones

**Nivel de precios:** $P_t=100\,(1+\pi_t)/(1+\pi^*)$.

**Cuentas del gobierno:**
- ingresos: $T=Y^P(\tau+\tau_{cyc}\,gap+tp)\,P/100$;
- gasto primario: $G\,P/100$.

**Tasa de interés de la deuda:** $i^G=r+\pi+sp$ (tasa real, inflación y spread del crédito).

**Deuda pública:**
$$D_t=\frac{D_{t-1}(1+i^G)-PB_t-\tfrac12 i^G D_{t-1}}{1-\tfrac12 i^G}$$
Los intereses son $i^G\left[D_{t-1}+\tfrac12(D_t-D_{t-1})\right]$.

**Financiamiento:**
- el interno es una fracción fija del déficit;
- dentro de él, el banco central aporta otra fracción fija;
- el resto es externo y aparece en la balanza de pagos.

**Base monetaria** (demanda de dinero):
$$B_t=B_{ref}\left[1+\mu_\pi(\pi-\pi^*)+\mu_{gap}\,gap+\mu_i(r+\pi-\bar r-\pi^*)\right]+OL$$

**Balance del banco central:** $B=RIN+CG+OAIN$. Los otros activos internos netos (OAIN) son el residuo.

## Intuición

- Un shock fiscal expansivo eleva el gap y los ingresos cíclicos, pero amplía el déficit y la deuda.
- Una venta de reservas reduce las RIN. Si la base monetaria no cambia, el banco central **esteriliza**, es decir, aumenta su crédito interno. La fila «Esterilización» lo mide frente al escenario sin shocks (celda L71).

## Diferencias con la hoja (D-30)

En la columna alt(i), la celda L9 suma dos veces el shock de impuestos. Aquí se cuenta una vez, como en las columnas J y N.
