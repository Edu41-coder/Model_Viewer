# Probabilidad de los shocks externos de cada escenario

**Qué muestra.** Para cada escenario, la probabilidad de un shock tanto o más adverso que el supuesto, con las mismas distribuciones que el gráfico de valor en riesgo. Las fórmulas siguen las celdas N81, N98 y N119 de la hoja *Streamlined Dashboard*.

## Ecuaciones

- **efp:** $P(efp\ge efp_s)=1-\Phi\!\left(\dfrac{efp_s-\mu_{efp}}{\sigma_{efp}}\right)$.
- **TT:** $P(\ln TT\le TT_s)=\Phi\!\left(\dfrac{TT_s-\mu_{TT}}{\sigma_{TT}}\right)$.
- **Conjunta:** el producto de las dos, que supone independencia.

Aquí $efp_s$ es el **efp del equilibrio**. Incluye el que induce un flujo de la cuenta financiera $ka$ (D-30).

## Intuición

Sirve para calibrar los escenarios. Un escenario cuya probabilidad conjunta está por debajo del 1 % es un caso extremo de estrés, no un escenario central.

## Diferencias con la hoja (D-30)

La hoja calcula un «VaR conjunto» como producto de cuantiles. Eso no es un cuantil de la distribución conjunta, así que no se reproduce.
