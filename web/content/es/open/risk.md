# Riesgo externo: valor en riesgo (VaR)

**Qué muestra.** Cuánto caería el gap si los shocks externos fueran tan malos como su cuantil del 1 %, 5 % o 10 %. Sigue la hoja *Streamlined Dashboard*, filas 77–153.

## Ecuaciones

**Shocks:** el $efp$ y $\ln TT$ se tratan como normales:
- $efp\sim N(\mu_{efp},\sigma_{efp})$, con $\mu_{efp}=\rho\,\ln TT$ si $\ln TT<0$;
- $\ln TT\sim N(\mu_{TT},\sigma_{TT})$.

**VaR de cada shock a nivel $\alpha$:**
- efp: $efp_\alpha=\Phi^{-1}(1-\alpha)$;
- ln TT: $TT_\alpha=\Phi^{-1}(\alpha)$.

**Impacto en el gap:** el modelo es lineal, así que basta multiplicar por las derivadas del equilibrio:
$$\Delta gap=\frac{\partial gap}{\partial efp}\,efp_\alpha\qquad\Delta gap=\frac{\partial gap}{\partial \ln TT}\,TT_\alpha+\frac{\partial gap}{\partial efp}\,\rho\,TT_\alpha$$

**«Doble golpe»:** la caída de los TT arrastra un aumento del efp, $\max(\rho\,TT_\alpha,0)$, con las correlaciones de los casos (b) y (c).

## Intuición

- Cuanto más negativa es la correlación entre efp y TT, más se suman los dos golpes. Una caída de los precios de exportación suele coincidir con una salida de capitales.
- El VaR no es una previsión: es el tamaño del daño en un escenario adverso de probabilidad dada.

## Diferencias con la hoja (D-30)

- **Cuantil del 10 %:** la hoja usa $\Phi^{-1}(1-0{,}909)$, es decir el 9,1 %. Aquí se usa el 10 %.
- **Celdas R136–R138:** omiten el suelo en 0 del efp inducido. Aquí se aplica, como en las demás columnas.
