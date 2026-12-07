# Trayectorias tras un shock (Dinámica / Macronia)

**Qué muestra.** La respuesta, periodo a periodo, de las variables elegidas (gap, $\pi$, $r$, $i$, $q$, $nx$) a un shock con el perfil elegido. El modelo es el abierto ampliado (apéndice, A1–A6), que incluye el del paper como caso particular.

## Ecuaciones

**Regla de Taylor con suavizado (A4):**
$$i_t=\rho\,i_{t-1}+(1-\rho)\big[\bar r+\pi^e+\beta_\pi(\pi_t-\pi^*)+\beta_{gap}gap_t+\beta_{efp}efp_t\big]+r^{DISC}_t$$

**Acelerador (A2):** la inversión responde también al gap, $I\ni\varphi_{Icyc}\,gap$, lo que reduce el denominador de la IS y amplifica los shocks.

**Equilibrio de cada periodo** (A6): igual que (29), con coeficientes $\tilde b$ y un término $\rho(i_{t-1}-\pi^e-\bar r)$ que **arrastra** la tasa del periodo anterior. Se parte de $i_{-1}=\bar r+\pi^*$.

## Perfiles de shock

| Perfil | Trayectoria |
|---|---|
| Impulso | solo en el periodo de inicio |
| Temporal | constante durante «Duración» periodos |
| Permanente | desde el inicio hasta el final |
| AR(1) | $s_t=\phi^{t-t_0}s_{t_0}$, con $\phi$ = «Persistencia» |

## Intuición

- **Sin suavizado** ($\rho=0$), el modelo es estático: cada periodo es el equilibrio de ese periodo y la respuesta copia el perfil del shock.
- **Con suavizado** ($\rho>0$), la política monetaria reacciona despacio y los efectos se prolongan después del shock.
- **Estabilidad.** La raíz de la dinámica es $\lambda=\rho\,\partial i/\partial r^{DISC}$ (D-20):
  - si $\lambda<0$ (cuando una relajación sube la tasa nominal), la respuesta **oscila**;
  - si $|\lambda|\ge1$, **explota**.
  - Los avisos indican en qué periodos ocurre.

$\rho$ y $\varphi_{Icyc}$ se cambian en la barra lateral, en el grupo «Dinámica».
