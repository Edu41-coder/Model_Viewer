# Manual de usuario

Model_Viewer muestra de forma interactiva los modelos de **Tanner (2017)**, *The Algebraic Galaxy of Simple Macroeconomic Models: A Hitchhiker's Guide* (IMF WP/17/123). Cambias parámetros y shocks con deslizadores y todos los gráficos se recalculan al instante, en el navegador. Solo el PIB potencial y las exportaciones a Excel o PDF se calculan con Python, en el servidor local.

Dirección: `http://localhost/Model_Viewer/web/` (con XAMPP en marcha: `sudo /opt/lampp/lampp start`).

---

## 1. La pantalla

La pantalla tiene tres zonas:

| Zona | Qué contiene |
|---|---|
| **Barra superior** | Sección del panel activo, número de paneles (1–4), **«País:»** con «Importar…» y «Gestionar…» (ver §8), preset de calibración, unidades, informe PDF / Excel, exportar e importar escenarios, «Restablecer», menú **«Ayuda ▾»** (manual de usuario, manual de test, «Notas sobre el paper», lista de errores, decisiones D-xx y errores del desarrollo) |
| **Barra lateral** (izquierda) | Escenarios y sus shocks; parámetros agrupados (largo plazo, hogares y fiscal, inversión, oferta, política monetaria, sector externo, crédito, dinámica); cuentas satélite y riesgo |
| **Paneles** (derecha) | 1 a 4 gráficos. Cada uno elige su sección, su gráfico, el régimen cambiario y sus unidades |

### Paneles

- **Panel activo.** Es el que tiene el borde azul; se activa al hacer clic en él. Los botones de sección de la barra superior cambian el panel activo.
- **Cabecera de cada panel:**
  - sección;
  - gráfico;
  - régimen (*Flexible* / *Fijo*) en la economía abierta;
  - «Unidades», para anular las unidades globales solo en ese panel;
  - «Exportar»;
  - el distintivo de avisos («Sin avisos», «⚠ 2 avisos»…). Al pulsarlo se despliegan los avisos.
- **Con 3–4 paneles,** los controles de cada gráfico (perfiles de la dinámica, métodos del PIB potencial, barrido…) se pliegan tras el botón **«⚙ Controles»** para dejar sitio al gráfico.
- **Pie de cada panel:** el desplegable **«Explicación: ecuaciones, intuición y qué desplaza cada curva»**. Muestra las ecuaciones con su número del paper, la intuición económica y qué desplaza la curva frente a qué es un movimiento a lo largo de ella.

### Las cinco secciones

1. **Economía abierta** (Parte IV, ec. 15–35). Es la sección principal.
   - **Régimen flexible:** ec. 24–30.
   - **Régimen fijo:** réplica de la hoja de tipo de cambio fijo de Tanner.
2. **Economía cerrada** (Partes II–III, ec. 1–14). Sirve de referencia y para comparar con la abierta.
3. **Estado estacionario** (Parte V, ec. 36–52). Ratios de largo plazo a partir de los parámetros profundos.
4. **Dinámica / Macronia** (Apéndice, ec. A1–A6). Trayectorias a lo largo de T periodos, con acelerador y suavizado de tasas.
5. **PIB potencial** del país activo (Bolivia de referencia; cualquier país importado, ver §8). Tres vías:
   - A, estructural;
   - B, inversión del modelo para un año;
   - C, estadística con series históricas.

---

## 2. Presets de calibración

| Preset | Para qué sirve |
|---|---|
| **Paper — economía cerrada** | Fig. 1–2, calibración exacta del Excel de Tanner |
| **Paper — economía abierta** | Fig. 4–6. El largo plazo es exacto; el corto plazo está **reconstruido** por ajuste a la Fig. 6 (error ≤ 0,05 p.p.) |
| **Tipo de cambio fijo** | Hoja *Main Dashboard* del libro de tipo fijo (valores exactos) |
| **Macronia** | Modelo ampliado de la hoja MAY2017: acelerador, spread de crédito, consumo sensible a la tasa, cuentas satélite |
| **Bolivia 2025** | Calibración propia: largo plazo con datos (WDI, PWT 11.0), Y^P estimado, corto plazo por MCO o del paper |
| **Otros países** («‹País› ‹año› (calibración propia, D-31)») | Mismo método que Bolivia, generado al guardar un país importado (ver §8). Aparecen primero en la lista y desaparecen si se borra el país o su calibración |

Al cambiar de preset se sustituyen los parámetros y los escenarios; la aplicación pide confirmación. Cada deslizador muestra un **distintivo de procedencia** del valor (Excel, reconstruido, paper, estimado, supuesto…). Al pasar el ratón por el distintivo se ve la celda o la fuente exacta.

---

## 3. Escenarios y shocks

- Hay **4 escenarios**: Base y Alt. 1–3. Cada uno tiene color y tipo de línea fijos (sólida, punteada, discontinua…), como en el paper. Las casillas de las pestañas muestran u ocultan cada escenario; el Base siempre está activo.
- Al hacer clic en una pestaña se seleccionan sus shocks para editarlos. Los **parámetros** son comunes a todos los escenarios; los **shocks** son propios de cada uno.
- **Cada deslizador tiene:**
  - un campo numérico, para escribir el valor exacto;
  - un botón **↺**, que restablece el valor del preset;
  - la línea «Valor del preset».

  Las filas modificadas se resaltan.
- **Shocks disponibles:**
  - gasto público (gp), impuestos (tp), oferta (ss), expectativas, política monetaria discrecional (r^DISC);
  - tasa externa, prima de riesgo, presiones financieras externas (efp), términos de intercambio y precios de exportación e importación, inflación externa;
  - demanda privada autónoma (modelo ampliado);
  - **flujos de la cuenta financiera** (ka): solo con tipo de cambio flexible;
  - **intervención cambiaria** (Δ reservas): solo afecta a las cuentas satélite.
- **Unidades:** todo se guarda internamente en fracciones (0,02 = 2 %). Los campos muestran porcentajes.

---

## 4. Unidades

En la barra superior (globales) o en «Unidades» de cada panel (anulación local):
- **tasas** en % o en puntos básicos;
- **flujos** en % de Y^P o en unidades monetarias, con la etiqueta de moneda editable (por ejemplo, «millones de Bs de 2017»);
- **tipo de cambio real** como índice (base 100; si sube, se deprecia) o como % de desviación.

Los niveles se calculan como Y^P·(1 + gap). Por eso, al cambiar Y^P cambian los niveles y no los resultados en %.

---

## 5. Catálogo de gráficos

**Economía abierta**
- IS/RR, Phillips y NX frente a q (Fig. 5).
- Gap por shock (Fig. 4) y por componente de la demanda (Fig. 6).
- Niveles.
- Precios relativos rpx, rpim y q (22′, 23′).
- Regla de Taylor (25).
- Marshall-Lerner ampliada (Fig. 7) y mapa de regiones (35).
- Barrido de estática comparativa: cualquier variable frente a cualquier parámetro o shock.
- Multiplicadores y panel de restricciones.
- Tabla de resultados.
- **Cuentas de la hoja ampliada** (solo flexible): balanza de pagos, deuda externa y reservas, cuentas fiscales y banco central, valor en riesgo y probabilidad de los shocks externos.

**Economía cerrada**
- IS/RR y Phillips (Fig. 2), gap por shock (Fig. 1) y por demanda.
- Niveles, regla de Taylor (10) y comparación con la abierta.
- Barrido, multiplicadores, restricciones y tabla.

**Estado estacionario.** Una variable de largo plazo (K^SS, Y^SS, ω, x, ψ, c…) frente a un parámetro profundo; composición del PIB de largo plazo; tabla de ratios.

**Dinámica.** Trayectorias tras un shock con perfil:
- tipos de perfil: impulso, temporal, permanente o AR(1);
- IS/RR por periodo;
- efecto de ρ (suavizado) y de φ_Icyc (acelerador).

**PIB potencial.** Vía A, B o C (ver §7).

---

## 6. Avisos y restricciones

La aplicación **avisa sin bloquear**: el cálculo continúa y el distintivo del panel indica cuántos avisos hay. Ejemplos de aviso:
- denominador de la IS con signo anómalo;
- φ_Ir − η_nx ≥ 0;
- condición de Marshall-Lerner ampliada;
- dinámica oscilante o explosiva;
- extensiones de Macronia ignoradas en la economía cerrada o con tipo fijo;
- flujo de capitales que exige un efp muy grande.

El panel **«Panel de restricciones»** las reúne todas con su explicación.

Las discrepancias encontradas en el paper y en las hojas de Excel, y cómo se resuelven, están en **«Ayuda ▾ → Notas sobre el paper»**. La lista completa, que incluye también los errores de los datos y del desarrollo, está en **«Ayuda ▾ → Lista de errores»**.

---

## 7. PIB potencial (sección 5)

Esta sección se calcula en Python, bajo demanda. Se elige la vía y se pulsa **«Calcular»**.

- **A · Estructural.** Y^P = Y^SS a partir de los parámetros profundos (ec. 40 y 46). Muestra Y^P frente a cada parámetro.
- **B · Inversión del modelo.** A partir de los datos observados de un año, deduce el gap por la curva de Phillips (26), la regla de Taylor (25) y la IS (24); Y^P = Y/(1 + gap). La dispersión entre las tres estimaciones sirve de diagnóstico de la calibración. Los valores se pueden escribir a mano. Con los datos de un país, la tasa i es la misma serie con la que se calibró su r̄ (D-32).
- **C · Estadística.**
  - Métodos: filtro HP (λ elegible), tendencia lineal y log-lineal, función de producción Cobb-Douglas y filtro de Kalman (con o sin curva de Phillips).
  - Gráficos: PIB observado y potencial, gap por método, sensibilidad a λ y tabla.
  - **Datos:** los del país activo (selector «País»). Cada país puede tener una serie anual, otra con proyecciones y otra trimestral.
  - **Ruptura estructural:** las fechas que declara el país. En Bolivia, 2011–2012 (fijación a 6,96 Bs/USD) y 2026 (flotación desde el 29-jun-2026). Los filtros pueden sesgarse cerca de esas fechas.
  - Los **datos sintéticos** llevan una franja roja: «DATOS SINTÉTICOS — no son datos reales de ningún país».
  - **Sin países guardados**, la sección muestra «No hay ningún país cargado», con el botón **«Importar un país…»**, y solo ofrece los datos sintéticos.

Cada vía permite llevar su Y^P anual a las secciones 1–4:
- vía A: **«Usar este Y^P en los modelos»**;
- vía B: **«Usar Y^P = … (mediana) en los modelos»**;
- vía C: el botón **«Usar»** de cada método, en el gráfico «C · Tabla y «Usar este Y^P»».

---

## 8. Datos de otros países

Cada país es un **paquete** guardado en el servidor: sus series (anual, con proyecciones, trimestral), los valores que el modelo necesita (moneda, tipo de cambio nominal, régimen cambiario, rupturas, π*, α…), el último informe de verificación y, si se pide, su calibración para las secciones 1–4. Puede haber varios guardados a la vez; Bolivia es uno más y también se puede borrar.

- **«País:»** (barra superior) elige el país activo. La sección 5 pasa a sus datos, y la aplicación pregunta si se carga también su calibración en las secciones 1–4.
- **«Importar…»** abre un asistente de cinco pasos:
  1. **Origen.** Uno de estos tres:
     - **Descarga por código ISO3** (p. ej. PER), del Banco Mundial (WDI), el FMI (WEO), la Penn World Table y, si lo tiene, la tasa de política monetaria del BIS (no está para Bolivia ni para las economías dolarizadas). Requiere conexión; la primera vez tarda unos 40 s (se guarda la Penn World Table de todos los países) y después unos 5 s.
     - **Subir un CSV** con el formato de la **plantilla** (botón para descargarla): columna `periodo` (2015, 2015Q1…) e `Y` obligatorias; tasas en fracción (0,05 = 5 %). Sirve para series trimestrales o de fuentes nacionales.
     - **Restaurar una copia (zip)** exportada antes con «Exportar».
  2. **Valores del modelo.** Cada campo trae una **sugerencia** con su motivo. Hay que indicar la **fuente** y las **unidades** de cada CSV. Se puede añadir otra serie. Aquí se elige también la **tasa para r̄** (ver abajo).
  3. **Verificación.** Informe en tres niveles:
     - **Errores** (de estructura): impiden guardar. Por ejemplo, faltan `periodo` o `Y`, hay periodos repetidos o números no válidos.
     - **Avisos de plausibilidad**: tasas en % en vez de fracción, saltos atípicos, huecos, identidad del gasto…
     - **Avisos de coherencia con el modelo**: restricciones de la calibración de prueba (opcional).

     Arriba, «✔ Sin errores» o «✖ Hay errores». Con errores, «Siguiente →» queda desactivado; los avisos no bloquean: se leen, se corrigen si procede y se sigue. Una tabla indica qué métodos de la sección 5 permite cada serie.
  4. **Países guardados.** Para cada uno, **conservar** o **borrar** (con la opción de exportarlo antes en zip). Si el país ya existe, se pide confirmación para sustituirlo.
  5. **Guardar**, con o sin calibración, y elegir si se usa el país al cerrar. La página se recarga con el país nuevo.
- **«Gestionar…»** lista los países guardados con sus botones: **Usar**, **Exportar** (zip), **(Re)calibrar**, **Quitar calibración** y **Borrar**. El borrado es real, tras confirmación: si se quiere conservar, conviene exportarlo antes. También muestra el espacio ocupado y permite **vaciar la caché** de descargas.

**Calibración de un país.** Usa el mismo método que Bolivia (D-25): el largo plazo, con medias de los datos; Y^P, con la mediana del potencial de los métodos estadísticos; el corto plazo, por MCO cuando hay datos y del paper si no. Avisa si r̄ sale fuera de [−2 %, 8 %], si la ψ del modelo se aleja de la observada o si muchos parámetros vienen del paper. Son valores de partida: conviene revisarlos con los deslizadores.

**Tasa para r̄ (D-32).** r̄ es la tasa de interés real neutral: fija el capital de largo plazo (ec. 45) y es la referencia de la regla de Taylor (25) y de la IS (24). Se calcula como la media de los últimos 20 años de la tasa real (i − π) de la serie elegida:

| Opción | Qué usa |
|---|---|
| **Automática** (por defecto en los países nuevos) | La tasa de política si hay al menos 8 años; si no, la pasiva; si no, la activa |
| **Tasa de política monetaria** | La del banco central (BIS) |
| **Tasa pasiva** / **Tasa activa** | Las de depósitos y préstamos del WDI. La activa incluye el diferencial bancario y puede salir muy alta (Perú: 14,2 %) |
| **Implícita por la inversión** | La que cuadra la inversión observada en el largo plazo: r̄ = α(1 − τ)δ/ψ − δ |
| **Valor manual** | El que escribas, en % |

- **Dónde se elige.** Tras «Comprobar con una calibración de prueba» (paso 3), una tabla compara todas las opciones: r̄, años de datos y la ψ de largo plazo que implica cada una frente a la observada. «Usar la opción marcada y recalibrar» la aplica. En un país guardado, **«Recalibrar…»** de «Gestionar» muestra la misma tabla.
- **Dónde más se usa.** La misma serie entra en la regresión de la inversión y en la regla de Taylor de la vía B.
- **Bolivia** sigue con la tasa activa (D-25), salvo que se cambie expresamente.

---

## 9. Guardar, exportar e informar

- **Estado automático.** Parámetros, escenarios, paneles y unidades se guardan en el navegador (localStorage) y se recuperan al volver.
- **«Exportar escenarios» / «Importar».** Guardan o leen un fichero JSON con parámetros, escenarios y disposición. «Restablecer» vuelve a los valores del preset actual.
- **«Exportar» de cada panel:**
  - CSV en dos variantes: «Excel en español» (con «;» y coma decimal) o estándar;
  - Excel;
  - PNG;
  - PDF del gráfico, con o sin su explicación.
- **«Informe PDF / Excel…»** (barra superior) genera:
  - un informe PDF con parámetros, escenarios, resultados por régimen, descomposición del gap, avisos, los gráficos de los paneles visibles y sus explicaciones;
  - o un Excel con todos los paneles.

  Python recalcula los resultados y comprueba que coinciden con los del navegador.

---

## 10. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| La página no carga | Arranca XAMPP: `sudo /opt/lampp/lampp start` |
| «Calcular» del PIB potencial o la exportación a Excel/PDF fallan | Comprueba que existe `.venv` (ver CLAUDE.md, «Entorno y comandos») |
| Un gráfico no dibuja nada | Mira los avisos del panel. Las cuentas satélite solo existen con tipo **flexible** |
| La interfaz queda en un estado raro | Pulsa «Restablecer» o borra los datos del sitio en el navegador |
| El Kalman tarda unos segundos | Es normal: se carga statsmodels (≈ 4 s) |
| La descarga de un país falla | Comprueba la conexión a internet. Si una fuente no responde, se puede subir el CSV a mano con la plantilla |
| En el paso 3 del asistente, «Siguiente →» está desactivado | El informe tiene errores («✖ Hay errores»): corrígelos en el CSV o completa la fuente y las unidades en el paso 2 |
| No aparece ningún país | Se borraron todos: usa «Importar…». Bolivia se reconstruye con `.venv/bin/python -m engine.tools.fetch_bolivia build` y `engine.tools.calibrate_bolivia` |

Para comprobar la aplicación paso a paso, usa el **Manual de test**.
