# Vía C — Tabla y «Usar este $Y^P$»

**Qué muestra.** Para cada método, el PIB potencial y la brecha del último periodo **observado**. Con la serie «con proyecciones», los años proyectados del FMI no cuentan: la tabla usa el último año con datos (2025) y una nota da, solo como información, el $Y^P$ al final de la proyección (D-34). Con datos trimestrales, aparece también el **$Y^P$ anual** que usan los modelos, igual a 4 veces el trimestral (D-21).

**Botón «Usar».** Copia ese $Y^P$ a las secciones 1–4 (economía abierta, cerrada, estado estacionario y dinámica). Así se **reescalan los niveles** (PIB, consumo, exportaciones… en millones de Bs), pero **no cambian los resultados en %**, porque el modelo está escrito en desviaciones respecto a $Y^P$.

## ¿Qué método usar?

No hay una respuesta única. Criterios razonables:

| Criterio | Método recomendado |
|---|---|
| **Coherencia con el modelo** | la función de producción usa la misma tecnología Cobb-Douglas que el estado estacionario (Parte V) |
| **Robustez** | la mediana de varios métodos. Es lo que hace el preset de Bolivia: mediana de HP, función de producción y Kalman = 337 669 millones de Bs de 2017 (D-25) |
| **Evitar** | la tendencia log-lineal cuando el crecimiento ha cambiado de ritmo |

Con datos **sintéticos**, la tabla añade la correlación y el error (RMSE) frente al gap verdadero, que se conoce porque se generó. Sirve para comparar los métodos en condiciones controladas.
