# Mapa de regiones de la condición EML (35)

**Qué muestra.** El valor de la condición de Marshall-Lerner ampliada para una rejilla de valores de $\eta_{nx}=\eta_x-\eta_{im}$ (eje horizontal) y de la propensión cíclica a importar $im_{cyc}$ (eje vertical). El resto de parámetros son los actuales.
- **Azul:** una relajación monetaria **mejora** la balanza comercial.
- **Naranja:** la **empeora**.
- La línea negra es la frontera $EML=0$ y la cruz es la calibración actual.

## Ecuación (35, D-10)

$$EML(\eta_{nx},im_{cyc})=\eta_{nx}\Big[\frac{b_{RRgap}}{den}+1\Big]+\frac{im_{cyc}}{den},\qquad den=\frac{k}{D}-b_{RRgap}$$

$den$ también depende de ambos parámetros, a través de $k=1-(1-\sigma_{cyc})(1-\tau)+im_{cyc}$ y de $D=\varphi_{Ir}-\eta_{nx}$. Por eso la frontera no es exactamente una recta.

## Intuición

- **Más elasticidad comercial ($\eta_{nx}$):** el efecto precio pesa más y la relajación mejora la balanza.
- **Más propensión a importar ($im_{cyc}$):** el efecto renta pesa más y la relajación la empeora.

Si $\eta_{nx}=0$, la relajación siempre empeora la balanza, porque solo actúa el efecto renta.

**Uso práctico.** En la calibración de Bolivia las exportaciones son poco sensibles al tipo de cambio (gas y minerales: $\eta_x=0{,}08$) y la propensión a importar es alta ($im_{cyc}=0{,}63$). Aun así, la cruz cae en la zona azul ($EML\approx0{,}13$), porque la elasticidad de las importaciones se tomó del paper ($\eta_{im}=-0{,}4$) y por sí sola garantiza el efecto precio. Si el usuario reduce $|\eta_{im}|$, la cruz se acerca a la frontera: el resultado depende sobre todo de ese parámetro, que no se pudo estimar con los datos.
