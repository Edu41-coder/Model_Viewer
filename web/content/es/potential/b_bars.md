# Vía B — Gap implícito por ecuación del modelo

**Qué muestra.** Con los datos observados de un año (o los introducidos a mano), cada ecuación del modelo se resuelve para la brecha de producto. Se obtienen hasta tres estimaciones, y $Y^P=Y/(1+gap)$ para cada una.

## Ecuaciones invertidas (D-21)

- **Phillips (26):** $gap=\eta\,(\pi-\pi^e-\theta\,efp)+ss$. Con tipo fijo, $\pi^e\to\pi^{EXT}$.
- **Taylor (25), con suavizado:**
$$gap=\frac{\frac{i-\rho\,i_{t-1}-r^{DISC}}{1-\rho}-\bar r-\pi^e-\beta_\pi(\pi-\pi^*)-\beta_{efp}\,efp}{\beta_{gap}}$$
  No existe con tipo fijo, porque no hay regla de Taylor.
- **IS:** el gap con el que la demanda $C+I+G+X-IM$ es coherente con la tasa real observada, $r=i-\pi$.

## Cómo leerlo

**La dispersión es el diagnóstico.**
- Si las tres estimaciones coinciden, los datos del año son coherentes con la calibración.
- Si difieren, alguna ecuación no describe bien la economía ese año, o algún parámetro está mal calibrado.
- Se avisa si el rango supera 2 puntos (aviso) o 0,5 puntos (informativo). Se propone la **mediana**.

**Para Bolivia, esta vía es poco fiable:**
- la inflación de 2025 refleja sobre todo la depreciación, y no el gap;
- el BCB no sigue una regla de Taylor;
- la IS da valores muy estables.

Se recomienda la vía C (D-25).

Si no hay dato de $\pi^e$, se usan **expectativas adaptativas**: la inflación del año anterior.

**Qué tasa es $i$ (D-32).** En los datos de un país, $i$ y su valor del año anterior $i_{t-1}$ salen de la misma serie con la que se calibró $\bar r$ («Tasa para r̄» al importar o en «Gestionar países»):
- tasa de política monetaria, pasiva o activa;
- si se eligió «automática», «implícita» o «manual», la serie de mercado que toma la opción automática.

Así, Taylor e IS comparan $i-\pi$ con un $\bar r$ medido con la misma tasa. Bolivia usa la tasa activa (D-25). Si ese año falta el dato, se usa la siguiente serie disponible y se avisa. Un valor de $i$ escrito a mano siempre manda.
