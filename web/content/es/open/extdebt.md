# Deuda externa y suficiencia de reservas

**Qué muestra.** La sostenibilidad externa de cada escenario, con los indicadores de la hoja *External Sector Dashboard* (filas 64–95), en el modo A y con tipo de cambio flexible:
- deuda externa;
- cuenta corriente primaria que estabiliza la deuda;
- posición de inversión internacional;
- reservas.

## Ecuaciones

**Deuda externa** (regla de medio periodo, celda J68):
$$D^*_t=\frac{(1+i^{USD})D^*_{t-1}-PCA_t-NDF_t-\tfrac12 i^{USD}D^*_{t-1}}{1-\tfrac12 i^{USD}}$$
- $PCA$ es la cuenta corriente primaria (comercio + transferencias);
- $NDF$ son los flujos que no crean deuda: IED + cartera − $\Delta R$.

**Saldo primario que estabiliza la deuda (J77):**
$$pca^{*}=\frac{r-g}{1+g}\,\frac{D^*_t}{PIB^{USD}_t}-ndf_t$$
Si la cuenta corriente primaria efectiva queda por debajo de $pca^*$, la deuda tiende a crecer.

**Reservas:**
- años de amortización (amortización = 10 % de la deuda);
- cobertura de la deuda a corto plazo;
- meses de importaciones;
- relación con $M2$ (multiplicador × base monetaria).

## Intuición

- Una depreciación aumenta el peso de la deuda en dólares, medido en moneda nacional. Aquí todo se expresa en USD y la depreciación actúa a través del PIB en dólares.
- Vender reservas para sostener la moneda reduce las coberturas. Es la contrapartida de la «defensa» del tipo de cambio.

## Diferencias con la hoja (D-30)

- **Meses de importaciones:** la hoja divide las reservas por las **exportaciones** (J95); aquí se usan las importaciones.
- **Deuda a corto plazo:** la hoja suma dos veces la variación de reservas (J48); aquí se cuenta una vez.
