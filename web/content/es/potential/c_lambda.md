# Vía C — Sensibilidad del filtro HP a λ

**Qué muestra.** La brecha de producto del filtro HP para varios valores del parámetro de suavizado:
- datos anuales: $\lambda\in\{6{,}25;\,25;\,100;\,400;\,1\,600\}$;
- datos trimestrales: $\lambda\in\{100;\,400;\,1\,600;\,6\,400;\,25\,600\}$.

## Ecuación

$$\min_{\tau}\ \sum_t(\ln Y_t-\tau_t)^2+\lambda\sum_t(\tau_{t+1}-2\tau_t+\tau_{t-1})^2$$

## Intuición

- **Con un $\lambda$ pequeño,** la tendencia sigue de cerca al PIB y los gaps son pequeños: casi todo se atribuye al potencial.
- **Con un $\lambda$ grande,** la tendencia es casi una recta y los gaps son grandes: casi todo se atribuye al ciclo.

Los valores convencionales son 100 (anual) y 1 600 (trimestral). Para datos anuales también se usa 6,25 (Ravn-Uhlig).

**Para qué sirve.** Si el signo del gap reciente cambia con $\lambda$, la conclusión «la economía está por encima o por debajo de su potencial» **no es robusta** con este método.
