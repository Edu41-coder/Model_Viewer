# Multiplicadores 

**Qué muestra.** Una tabla con el efecto de un shock de +1 punto porcentual sobre cada variable endógena: gap, $\pi$, $r$, $i$ (y en la economía abierta, $q$ y $nx$). El fondo azul indica un efecto positivo y el naranja, uno negativo; la intensidad es proporcional al tamaño.

## Cómo se calculan

El modelo es **lineal** en los shocks. Por eso el multiplicador de un shock $s$ sobre una variable $y$ es
$$m_{y,s}=y^{eq}(s=1\,\text{p.p.})-y^{eq}(\text{sin shocks}),$$
y vale para cualquier tamaño del shock y para cualquier combinación, porque los efectos se suman.

Por ejemplo, para el gap, el multiplicador fiscal es $\frac{1}{D\cdot den}$ y el de la relajación monetaria es $\frac{1}{den}$, según (29).

## Lectura

- **Signos esperados con una calibración «normal»:**
  - el gasto público aumenta el gap y la inflación;
  - una relajación ($r^{DISC}<0$) aumenta el gap (el multiplicador mostrado es para +1 p.p., es decir, un endurecimiento);
  - un $efp$ positivo deprecia la moneda ($q>0$).
- **Unidades:** $q$ está en % de desviación y $nx$, en % de $Y^P$; el resto en puntos porcentuales.
- **Shocks disponibles:**
  - con tipo flexible, también $dd_c$ y $dd_i$ (demanda privada autónoma del modelo ampliado);
  - con tipo fijo, la inflación externa $\pi^{EXT}$, que no tiene efectos reales: su multiplicador sobre el gap es 0.
