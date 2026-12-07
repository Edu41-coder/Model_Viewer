// Unidades y formato (capa de presentación; internamente todo son fracciones decimales, D-08).

const nf = (d) => new Intl.NumberFormat("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d });

export function fmtNum(v, d = 2) {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return nf(d).format(v);
}

/** Unidades efectivas de un panel: global con anulación por panel. */
export function effectiveUnits(globalUnits, panelUnits = {}) {
  const u = { ...globalUnits };
  for (const [k, v] of Object.entries(panelUnits)) if (v && v !== "global") u[k] = v;
  return u;
}

/** Conversores por tipo de magnitud. Devuelven {f(v) → número mostrado, suffix, axis}. */
export function rateConv(units) {
  return units.rates === "bp"
    ? { f: (v) => v * 10000, suffix: " pb", axis: "pb", d: 0 }
    : { f: (v) => v * 100, suffix: " %", axis: "%", d: 2 };
}

export function flowConv(units, Y_P) {
  return units.flows === "money"
    ? { f: (v) => v * Y_P, suffix: ` ${units.currency}`, axis: units.currency, d: 2 }
    : { f: (v) => v * 100, suffix: " % de Y^P", axis: "% de Y^P", d: 2 };
}

/** Nivel (ya en unidades monetarias, p. ej. Y = Y^P(1+gap)). */
export function levelConv(units) {
  return { f: (v) => v, suffix: ` ${units.currency}`, axis: units.currency, d: 2 };
}

export function rerConv(units) {
  return units.rer === "pct"
    ? { f: (q) => q * 100, suffix: " %", axis: "q (% de desviación; sube = depreciación)", d: 2 }
    : { f: (q) => 100 * (1 + q), suffix: "", axis: "q (índice, base 100; sube = depreciación)", d: 1 };
}

export const UNIT_OPTIONS = {
  rates: [["pct", "%"], ["bp", "puntos básicos"]],
  flows: [["pctYP", "% de Y^P"], ["money", "unidades monetarias"]],
  rer: [["index", "índice (base 100)"], ["pct", "% de desviación"]],
};

/** Etiqueta de shock/parámetro con su tipo de magnitud (para el campo numérico). */
export function displayScale(kind) {
  return kind === "rate" || kind === "share" ? 100 : 1;
}

export function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
