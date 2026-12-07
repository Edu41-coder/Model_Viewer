# Notas sobre el paper y las hojas de cálculo

Esta aplicación implementa los modelos de **Tanner (2017), *The Algebraic Galaxy of Simple Macroeconomic Models*, IMF WP/17/123**.
Al programarlos se detectaron algunas erratas en el paper y algunas incoherencias en las hojas Excel del autor. Esta página explica cada una, cómo se corrige y cómo se comprobó.
Las referencias D-xx remiten al registro de [Decisiones de modelización](ayuda.html?doc=decisiones) del proyecto.

La lista completa, que incluye también los problemas de los datos y los errores propios del desarrollo, está en la [lista exhaustiva de errores](ayuda.html?doc=errores).

## Índice

**Erratas y omisiones del paper**

| Nota | D-xx | Error |
|---|---|---|
| 1 | D-15 | Signo de $im_{cyc}$ en el denominador de la IS abierta (24), (28) y (29) |
| 2 | D-02 | Signo en la IS del apéndice (A3): $(\varphi_{Ir}+\eta_{nx})$ debe ser $(\varphi_{Ir}-\eta_{nx})$ |
| 3 | D-10 | Signo invertido de la condición de Marshall-Lerner ampliada (35) |
| 4 | D-16 | (A5b): $\rho/\theta$ debe ser $\rho\,\theta$ |
| 9 | D-18 | El ejemplo cerrado no cumple su propia coherencia nominal (nota 6) |
| 11 | D-20 | Con la calibración del paper, el suavizado de tasas da una dinámica oscilante o explosiva. No es una errata, sino una consecuencia no comentada |
| 6 | D-05 | La calibración de corto plazo de las Fig. 4–6 no está publicada; hubo que reconstruirla |
| 13 | D-03 | Convención de signo de $\eta_{im}$: el texto la fija negativa y la ecuación no la refleja |

**Errores de las hojas Excel**

| Nota | D-xx | Error |
|---|---|---|
| 5 | D-06 | Hoja de tipo fijo: las fórmulas de los shocks de oferta e inflación externa rompen $Y=C+I+G+X-IM$ |
| 7 | D-13 | Hoja ampliada: el shock de inversión se suma en niveles en un sitio y en % en otro |
| 8 | D-17 | Hojas: salarios distintos entre sectores en el estado estacionario |
| 10 | D-19 | Hoja ampliada: shock de oferta sin dividir por J95; efp sumado íntegramente al spread |
| 12 | D-30 | Cuentas satélite: 7 errores (J38, J48, J95, L9, N132, R136–R138, «VaR conjunto») y valores pegados a mano |
| 14 | D-07 | Celda «Sigma» que actúa como α |
| 15 | D-11, D-12 | Empleo sectorial fijado a mano y ratios de largo plazo parametrizados al revés que el paper |

---

## 1. Signo de la propensión marginal a importar en la curva IS abierta — ec. (24), (28) y (29) · D-15

**El paper imprime** el denominador de la IS abierta como
$$\{1-[(1-\sigma_{cyc})(1-\tau)+im_{cyc}]\}.$$

**Forma correcta:**
$$k = 1-(1-\sigma_{cyc})(1-\tau)\;+\;im_{cyc}.$$

**Por qué.** En la identidad $Y = C+I+G+X-IM$, las importaciones *restan* demanda. Si el producto sube un 1 %, las importaciones suben $im_{cyc}$ puntos, y eso reduce la demanda dirigida a la producción nacional. Por eso $im_{cyc}$ *aumenta* el denominador y *reduce* el multiplicador, que es el resultado clásico de que una economía más abierta tiene un multiplicador menor.

**Comprobación.**
- Con el signo impreso, la identidad del PIB deja de cumplirse en cuanto $im_{cyc}\neq 0$.
- Con el signo corregido, la identidad se cumple de forma exacta.
- Las hojas Excel de Tanner ya usan el signo correcto.

**Consecuencia.** Con la forma corregida, la aplicación reproduce las Figuras 4 y 6 del paper dentro del redondeo de las figuras.

---

## 2. Signo en la curva IS del apéndice — ec. (A3) · D-02

**El paper imprime** $(\varphi_{Ir} + \eta_{nx})$. **Forma correcta:** $(\varphi_{Ir} - \eta_{nx})$, como en la ec. (24) del cuerpo principal.

**Por qué.** Una subida de la tasa real reduce la inversión ($\varphi_{Ir}<0$) y además aprecia el tipo de cambio, lo que reduce las exportaciones netas ($-\eta_{nx}<0$). Los dos efectos van en la misma dirección, así que se suman con el mismo signo.

---

## 3. Signo de la condición de Marshall-Lerner ampliada — ec. (35) · D-10

**El paper imprime** la condición con el signo global invertido respecto a su propia ec. (34).

**Forma correcta:** una relajación monetaria mejora la balanza comercial si
$$\eta_{nx}\left[\frac{b_{RRgap}}{den}+1\right] + \frac{im_{cyc}}{den} \;>\; 0 .$$

**Por qué.**
- El primer término es el **efecto precio**: la relajación deprecia la moneda, y el comercio exterior mejora.
- El segundo es el **efecto renta**: como $den<0$, es negativo. La relajación eleva el producto, y con él las importaciones.

La condición se cumple cuando el efecto precio domina, que es lo que el texto del paper describe (Figura 7).

**Comprobación.** Se calculó numéricamente la variación de la balanza ante $r^{DISC}=-1\%$ y coincide exactamente con esta expresión.

---

## 4. Coeficiente de presiones externas con suavizado de tasas — ec. (A5b) · D-16

**El paper imprime** $\tilde b_{RRefp}=(1-\rho)b_{RRefp}-\rho/\theta$. Derivando a partir de (A5a), el término es $-\rho\,\theta$, porque procede de $\rho\,\pi_t$ y en la curva de Phillips $\pi_t$ contiene $\theta\,efp_t$. **Se usa $-\rho\,\theta$.**

---

## 5. Hoja de tipo de cambio fijo: shocks de oferta e inflación externa · D-06

**Problema.** En la hoja *Tanner Small Model Fixed Exchange Rate*, las fórmulas cerradas de la brecha de producto para el **shock de oferta** y la **inflación externa** no cumplen la identidad $Y=C+I+G+X-IM$. El error es de 0,7 % del PIB con un shock de oferta del 1 %, y del 22 % con un shock de inflación externa del 1 %. Los escenarios publicados en la hoja no usan esos shocks, por eso el error no se veía.

**Solución.** La brecha se obtiene de las ecuaciones estructurales de la propia hoja: paridad de intereses con tipo nominal fijo, curva de Phillips anclada en la inflación externa, e IS. La forma resultante:
- coincide con la hoja en todos sus escenarios publicados;
- cumple la identidad del PIB con cualquier combinación de shocks.

Una implicación económica: con un tipo de cambio nominal fijo, la inflación externa no tiene efectos reales en este modelo. Desplaza la inflación y la tasa nominal interna, pero no el tipo de cambio real.

---

## 6. Calibración de las Figuras 4–6 · D-05

El paper no publica todos los parámetros de su ejemplo de economía abierta, y ninguna hoja Excel los contiene completos.
- **Largo plazo:** procede exactamente de las hojas.
- **Cuatro parámetros de comercio exterior** ($\eta_x=0{,}4$, $\eta_{im}=-0{,}4$, $im_{cyc}=0{,}3$, $\theta=0{,}1$) se **reconstruyeron** ajustándolos a las cifras publicadas.
  - Reproducen las Figuras 4 y 6 dentro de su redondeo; el error máximo es de unas 0,05 centésimas de punto.
  - En la aplicación aparecen marcados como *reconstruidos*.

---

## 7. Hojas Excel: el shock de inversión en el modelo ampliado · D-13

En la hoja ampliada (*Macronia*), el shock de inversión se suma en niveles en la tabla de resultados, pero como porcentaje del PIB potencial en la descomposición del gap. **Se trata siempre como % de $Y^P$.**

---

## 8. Hojas Excel: salarios distintos entre sectores en el estado estacionario · D-17

**Problema.** En el estado estacionario de la economía abierta (ec. 43–52), los trabajadores pueden moverse entre el sector exportador y el no transable. Por eso sus salarios deben ser iguales (ec. 47). Las hojas del autor suponen la misma productividad en ambos sectores, pero fijan a mano casi todo el empleo en el sector no transable (97 %). El resultado es que **un trabajador exportador gana 2,86 veces más** que uno no transable (1,62 veces en el modelo Macronia), lo que contradice la propia ec. (47).

**Solución.** Con salarios iguales, la participación de las exportaciones en el PIB coincide con la participación del empleo exportador. La aplicación recalibra la productividad de cada sector para que:
- los salarios sean iguales;
- el PIB potencial, la participación de las exportaciones y la inversión de largo plazo sean **exactamente los mismos** que en el paper.

Así, todas las figuras del paper se reproducen igual, y el largo plazo queda microfundamentado de forma coherente.

**Qué permite.** En el modo "Igualación salarial", si sube el precio de las exportaciones (por ejemplo, el gas o los minerales en Bolivia) o la productividad exportadora, el modelo calcula cuánto empleo se desplaza al sector exportador y cómo cambia el PIB potencial. Es el mecanismo de la llamada *enfermedad holandesa*. El modo "Empleo fijo (como la hoja)" reproduce el Excel original.

---

## 9. El ejemplo de economía cerrada y la "coherencia" de la tasa nominal · D-18

El paper afirma (p. 12) que en su ejemplo una relajación monetaria discrecional mueve en la misma dirección la tasa real y la tasa nominal. **Para la tasa real es cierto, pero para la nominal no.** En el escenario alt(ii) de la Figura 1, el banco central se desvía 1 punto a la baja de la regla de Taylor:
- la tasa real baja de 2,82 % a 2,32 %;
- la inflación sube de 3,97 % a 4,55 %;
- por tanto, la tasa **nominal sube** de 6,79 % a 6,87 %.

Esto lo muestran las propias hojas del autor, y equivale a que no se cumple la condición de la nota 6 del paper. El modelo no está mal: es la interpretación del texto la que es inexacta. Por eso, con las calibraciones del paper, la aplicación muestra el aviso "coherencia nominal". Ocurre lo mismo en el ejemplo de economía abierta: una relajación de 1 punto baja la tasa real de 2,00 % a 1,62 %, pero la inflación sube de 3,00 % a 3,73 % y la nominal sube de 5,00 % a 5,35 %.

**Interpretación.** Con una curva de Phillips tan empinada ($\eta=0{,}7$), una relajación eleva tanto la inflación que la tasa nominal termina subiendo, aunque la tasa real baje. Si el usuario aumenta $\eta$ (una oferta más elástica), el aviso desaparece: desde $\eta=1$ en el ejemplo cerrado y desde $\eta=1{,}5$ en el abierto.

---

## 10. Hoja ampliada (Macronia): shock de oferta y spread de crédito · D-19

- **Shock de oferta.** Como en la hoja de tipo fijo, la fórmula del componente de oferta omite una división, y con un shock de oferta no nulo el PIB deja de cuadrar. La aplicación usa la forma derivada correctamente. Todas las demás fórmulas de la hoja se reprodujeron exactamente con 200 combinaciones de shocks.
- **Presiones externas y crédito.** En la hoja, las presiones financieras externas encarecen el crédito interno punto por punto. En el paper no ocurre. La aplicación lo trata como un parámetro, "Spread frente a efp": 1 en Macronia y 0 en el paper. Así ambos modelos conviven en el mismo motor.
- **Cuenta de capital, balanza de pagos, deuda y "valor en riesgo":** incluidos desde la etapa 11. Ver la nota 12.

---

## 11. Suavizado de tasas y estabilidad de la dinámica · D-20

Con suavizado ($\rho>0$, apéndice del paper), la tasa de interés de cada periodo depende de la del anterior. Si en el modelo una relajación monetaria **sube** la tasa nominal (ver la nota 9), la tasa oscila de un periodo a otro. Si además $\rho$ es alto, las oscilaciones crecen sin límite y la dinámica es **explosiva**.

Con la calibración del paper ($\eta=0{,}7$), la trayectoria oscila desde valores bajos de $\rho$ y explota con $\rho\approx0{,}7$. Con una oferta más elástica ($\eta\ge2$) o con la calibración Macronia ($\eta=5$), la dinámica es estable para cualquier $\rho<1$. La aplicación muestra un aviso en ambos casos (dinámica oscilante o explosiva).

---

## 12. Hoja ampliada (Macronia): cuentas satélite y valor en riesgo · D-30

La aplicación reproduce las cuentas fiscales, del banco central y externas de la hoja ampliada, y sus métricas de riesgo. Con los valores guardados en el libro coincide a 12 decimales. Por el camino se encontraron estos problemas de la hoja, que la aplicación corrige:

- **Tasa de interés en dólares, escenario base.** La fórmula del escenario base apunta a una celda vacía. Por eso solo en ese escenario la tasa de la deuda en dólares incluye la inflación externa causada por los términos de intercambio. La aplicación aplica el mismo ajuste en todos los escenarios.
- **Deuda a corto plazo.** La variación de reservas se suma dos veces. Con una intervención cambiaria, la balanza de pagos deja de cuadrar. Aquí se cuenta una vez.
- **«Reservas en meses de importaciones».** La hoja divide por las exportaciones. Aquí se usan las importaciones.
- **Ingresos fiscales del escenario alt(i).** El shock de impuestos se suma dos veces; en los otros escenarios, una. Aquí se cuenta una vez.
- **VaR al 10 %.** La hoja usa en realidad el cuantil del 9,1 %. Además, en uno de los casos de «doble golpe» falta el límite inferior en cero del efp inducido. Aquí se usan el 10 % y el límite en todos los casos.
- **«VaR conjunto».** La hoja multiplica dos cuantiles, y eso no es un cuantil de la distribución conjunta. No se reproduce; se muestran las probabilidades de cada shock y su producto.
- **Shock de cuenta de capital.** La hoja lo convierte en presiones financieras externas con un coeficiente cuya derivación no explica. Equivale a exigir que las exportaciones netas caigan exactamente en el flujo de capitales que entra, sin variación de reservas, que es lo que implica un tipo de cambio flexible. La aplicación lo calcula así para cualquier calibración. Si las exportaciones netas responden poco al tipo de cambio (como en la calibración de Bolivia), un flujo pequeño exige un efp muy grande, y se avisa.
- **Valores pegados.** La intervención cambiaria del escenario alt(i) está escrita a mano en la hoja. Aquí es un shock, «Intervención cambiaria (Δ reservas)».

---

## 13. Convención de signo de la elasticidad de las importaciones · D-03

El texto del paper (p. 17) indica que la elasticidad-precio de las importaciones es **negativa**, $\eta_{im}<0$. La ecuación de importaciones (18) la escribe sumando, $IM=Y^P[im+im_{cyc}\,gap+\eta_{im}\,rpim]$. Leída sin el texto, podría tomarse $\eta_{im}$ como positiva, y entonces cambiarían de signo la balanza comercial y la condición de Marshall-Lerner.

La aplicación sigue el texto al pie de la letra: $\eta_{im}<0$. Así, $\eta_{nx}=\eta_x-\eta_{im}>0$, y la condición de Marshall-Lerner en sentido estrecho es $\eta_x-\eta_{im}>0$. Las tres hojas del autor usan esta misma convención, lo que la confirma.

---

## 14. Hojas Excel: la celda «Sigma» actúa como α · D-07

En las hojas de la economía abierta, la celda etiquetada «Sigma» se usa en las fórmulas de estado estacionario como la **participación del capital α**. En otra celda, «Capital share», figura también α. Como las dos valen 0,3, el resultado no cambia, pero la etiqueta induce a error: en el paper, σ es la propensión a consumir.

La aplicación usa un único parámetro α. Los tests detectarían cualquier diferencia entre ambas celdas.

---

## 15. Hojas Excel: empleo sectorial y ratios de largo plazo · D-11, D-12

- **Empleo sectorial.** El paper determina el reparto del empleo entre sectores con la igualación de salarios (ec. 47b–c). Las hojas lo fijan a mano: el 97 % del empleo en el sector no transable en la hoja abierta y 1/1,2 en Macronia. Es incompatible con (47b) cuando las productividades de ambos sectores son iguales. Es el origen del problema de la nota 8. La sección «Estado estacionario» ofrece los dos modos: «Empleo fijo (como la hoja)» e «Igualación salarial (ec. 47)».
- **Ratios de largo plazo.** El paper fija la balanza $z$ y obtiene el consumo como residuo, $c=1-\psi-\gamma+z$ (ec. 52). Las hojas hacen lo contrario: fijan $c=0{,}65$ y obtienen las exportaciones netas como residuo. Las dos formas son equivalentes. La aplicación sigue la hoja y muestra $z=-nx$.

