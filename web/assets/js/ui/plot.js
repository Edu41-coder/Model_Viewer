// Utilidades comunes de Plotly: maqueta base, estilos de escenario y resolución de escenarios.
import { EXTENSION_PARAMS, makeParams, withParams } from "../engine/params.js";
import { solve } from "../engine/model.js";
import { SCENARIO_STYLES } from "./store.js";

export const AXIS = {
  gridcolor: "#eceef1", zerolinecolor: "#c9cdd3", linecolor: "#c9cdd3",
  tickfont: { color: "#5f6368", size: 11 }, title: { font: { color: "#5f6368", size: 12 } },
  automargin: true,
};

export function baseLayout(extra = {}) {
  return {
    margin: { l: 56, r: 24, t: 36, b: 78 },
    paper_bgcolor: "#ffffff", plot_bgcolor: "#ffffff",
    font: { family: "system-ui, sans-serif", size: 12, color: "#191919" },
    separators: ",.",
    hovermode: "closest",
    hoverlabel: { bgcolor: "#ffffff", bordercolor: "#c9cdd3", font: { color: "#191919" } },
    // leyenda anclada al borde inferior del contenedor: no se solapa con el título del eje X
    legend: { orientation: "h", yref: "container", y: 0.01, yanchor: "bottom", x: 0, font: { size: 11 } },
    xaxis: { ...AXIS }, yaxis: { ...AXIS },
    // barra de herramientas vertical, a la derecha: no tapa los títulos
    modebar: { orientation: "v", bgcolor: "rgba(255,255,255,0.8)", color: "#9aa0a6", activecolor: "#257de0" },
    ...extra,
  };
}

export const PLOT_CONFIG = {
  responsive: true, displaylogo: false,
  modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
  toImageButtonOptions: { format: "png", scale: 2, filename: "model_viewer" },
};

export function draw(el, traces, layout) {
  window.Plotly.react(el, traces, layout, PLOT_CONFIG);
}

export function lineStyle(k, width = 2) {
  return { color: SCENARIO_STYLES[k].color, dash: SCENARIO_STYLES[k].dash, width };
}

/** Marcador del equilibrio: ≥ 8 px con anillo del color de la superficie (dataviz). */
export function eqMarker(k) {
  return { size: 10, color: SCENARIO_STYLES[k].color, line: { color: "#ffffff", width: 2 } };
}

/** Resuelve todos los escenarios activos con los parámetros comunes. */
export function solveScenarios(state, mode) {
  let p;
  try {
    p = makeParams(state.params);
  } catch (e) {
    return { p: null, list: [], error: e.message };
  }
  // Las extensiones del modelo ampliado (Macronia) solo existen con tipo flexible: en la economía
  // cerrada y con tipo fijo se calculan a cero y se avisa (en lugar de no dibujar nada) (D-27).
  let extNotice = null;
  if (mode !== "flexible") {
    const active = EXTENSION_PARAMS.filter((n) => p[n]);
    const ddUsed = state.scenarios.some((s) => s.enabled && (s.shocks.dd_c || s.shocks.dd_i));
    const kaUsed = state.scenarios.some((s) => s.enabled && s.shocks.ka);   // D-30
    if (active.length || ddUsed || kaUsed) {
      p = withParams(p, Object.fromEntries(EXTENSION_PARAMS.map((n) => [n, 0])));
      extNotice = { code: "extensions_ignored", severity: "info", ref: "D-13, D-30", value: null,
        message: `Las extensiones del modelo ampliado (${[...active, ...(ddUsed ? ["dd_c/dd_i"] : []),
          ...(kaUsed ? ["ka (cuenta financiera)"] : [])].join(", ")}) ` +
          `solo existen con tipo de cambio flexible: aquí (${mode === "closed" ? "economía cerrada" : "tipo fijo"}) se toman como 0.` };
    }
  }
  const list = [];
  state.scenarios.forEach((s, k) => {
    if (!s.enabled) return;
    const shocks = extNotice ? { ...s.shocks, dd_c: 0, dd_i: 0, ka: 0 } : s.shocks;
    try {
      const res = solve(p, shocks, mode);
      if (extNotice) res.notices = [extNotice, ...res.notices];
      list.push({ k, name: s.name, shocks, res });
    } catch (e) {
      list.push({ k, name: s.name, shocks: s.shocks, error: e.message });
    }
  });
  return { p, list };
}

/** Avisos de todos los escenarios, sin duplicar códigos (indica en qué escenarios aparecen). */
export function collectNotices(list) {
  const m = new Map();
  for (const sc of list) {
    if (sc.error) {
      m.set(`error:${sc.k}`, { code: "error", severity: "error", message: sc.error, ref: "", where: [sc.name] });
      continue;
    }
    for (const n of sc.res.notices) {
      if (!m.has(n.code)) m.set(n.code, { ...n, where: [] });
      m.get(n.code).where.push(sc.name);
    }
  }
  return [...m.values()];
}

/** Rango de gaps que contiene todos los equilibrios con margen. */
export function gapGrid(list, n = 41) {
  const gs = list.filter((s) => !s.error).map((s) => s.res.gap);
  const lo = Math.min(-0.03, ...gs.map((g) => g - 0.03));
  const hi = Math.max(0.03, ...gs.map((g) => g + 0.03));
  return Array.from({ length: n }, (_, i) => lo + (hi - lo) * i / (n - 1));
}
