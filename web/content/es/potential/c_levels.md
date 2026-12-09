# Vía C — PIB observado y potencial por método

**Qué muestra.** El PIB observado (línea negra) y el PIB potencial estimado con cada método estadístico elegido. Las franjas sombreadas marcan los periodos cercanos a una **ruptura estructural**: en Bolivia, el inicio del tipo fijo en 2011–2012 y el paso a la flotación en junio de 2026 (D-14). Cerca de esas fechas, los filtros pueden sesgarse.

**Años proyectados (D-34).** Con la serie «con proyecciones», los años 2026–2031 se sombrean en gris con el rótulo «Proyección (no observado)». No son datos ni una predicción de la aplicación: el PIB de esos años crece al ritmo que prevé el FMI (WEO), y se añaden solo para atenuar el sesgo de final de muestra de los filtros. El potencial dibujado en esa franja es el de los filtros sobre esa proyección.

## Métodos

| Método | Cómo se estima $Y^P$ |
|---|---|
| **Filtro HP** | tendencia de $\ln Y$ que minimiza $\sum(\ln Y-\tau)^2+\lambda\sum(\Delta^2\tau)^2$, con $\lambda$ = 100 (anual) o 1 600 (trimestral) |
| **Tendencia lineal / log-lineal** | recta MCO sobre $Y$ o sobre $\ln Y$, con ruptura opcional de nivel o de pendiente |
| **Función de producción** | Cobb-Douglas: $\ln A=\ln Y-\alpha\ln K-(1-\alpha)\ln L$; $Y^P=e^{HP(\ln A)}K^\alpha e^{(1-\alpha)HP(\ln L)}$ |
| **Kalman** | componentes no observados: $y=y^*+c$, $y^*$ con deriva, $c$ un AR(2) estacionario con persistencia $\le0{,}95$ (D-26). Opcionalmente, con curva de Phillips $\pi-\pi^e=\kappa c$ |

## Cómo leerlo

- **Métodos estadísticos puros (HP, tendencias):** solo miran el PIB. Son sencillos, pero sufren el **sesgo de final de muestra**: el último dato pesa demasiado.
- **Función de producción:** explica el potencial por sus fuentes (capital, empleo, PTF). En Bolivia, $\alpha$ = 0,489, tomado de la participación laboral de la PWT.
- **Kalman:** separa la tendencia del ciclo con un modelo estadístico explícito. Para Bolivia va **sin** Phillips, porque la inflación, anclada al tipo fijo, no informa sobre el gap.
- **Tendencia log-lineal:** extrapola el crecimiento medio de todo el periodo. Si el crecimiento se frenó, sobrestima el potencial; en 2025, Bolivia mostraría un gap de −13,5 %.

Pulsa **Calcular** para estimar. El cálculo se hace en Python y no se repite con cada deslizador.
