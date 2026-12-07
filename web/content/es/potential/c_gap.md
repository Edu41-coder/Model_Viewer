# Vía C — Brecha de producto por método

**Qué muestra.** La brecha $gap=Y/Y^P-1$ según cada método, con las mismas franjas de ruptura que el gráfico de niveles. Para el Kalman se añade la **banda del 95 %**: la incertidumbre del ciclo estimado.

## Cómo leerlo

- **Coincidencias:** si los métodos coinciden en el signo y el tamaño del gap, la estimación es robusta. Si discrepan, el gap es incierto y conviene comparar con otras fuentes.
- **La banda del Kalman suele ser ancha.** Con datos anuales y un ciclo muy persistente, el modelo no puede separar bien la tendencia del ciclo. En Bolivia la persistencia está en su cota (0,95, D-26) y la banda es de varios puntos. El eje se ajusta a las estimaciones puntuales: la banda se recorta para no aplastar las demás series.
- **Final de muestra:** los últimos 1–2 periodos se revisarán cuando lleguen datos nuevos. Es una limitación conocida del HP y del Kalman suavizado.

**Ejemplo (Bolivia 2025):**

| Método | Gap 2025 |
|---|---|
| HP | −3,5 % |
| Función de producción | −1,4 % |
| Kalman | −2,5 % |

Los tres indican una economía por debajo de su potencial, pero con un grado incierto.
