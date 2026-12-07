// Simulación dinámica (sección 4): encadena equilibrios con la tasa nominal del periodo
// anterior (suavizado ρ, ec. A4–A6). Réplica de engine/model/dynamic.py.
import { makeShocks } from "./params.js";
import { solve, solveOpenExpanded, steadyStateNominalRate } from "./model.js";

export const SERIES = Object.freeze(["gap", "pi", "r", "i", "q", "q_index", "nx_ratio", "rpx",
  "rpim", "Y", "C", "I", "G", "X", "IM"]);

/** Trayectoria de un shock para t = 0..T−1 (t = 0 es el estado inicial, sin shock).
 *  kind: "impulse", "temporary" (duration periodos), "permanent", "ar1" (persistence). */
export function shockProfile(kind, size, T, { start = 1, persistence = 0.5, duration = 1 } = {}) {
  const out = new Array(T).fill(0.0);
  for (let t = start; t < T; t++) {
    const k = t - start;
    if (kind === "impulse") out[t] = k === 0 ? size : 0.0;
    else if (kind === "temporary") out[t] = k < duration ? size : 0.0;
    else if (kind === "permanent") out[t] = size;
    else if (kind === "ar1") out[t] = size * persistence ** k;
    else throw new Error(`Perfil de shock desconocido: '${kind}'`);
  }
  return out;
}

/** Simula T periodos. shockPaths: nombre del shock → array de T valores. */
export function simulate(p, shockPaths, T, mode = "flexible", i0 = null) {
  for (const [name, path] of Object.entries(shockPaths)) {
    if (path.length !== T) {
      throw new Error(`La trayectoria de '${name}' tiene ${path.length} valores; se esperan ${T}`);
    }
  }
  let iPrev = i0 === null || i0 === undefined ? steadyStateNominalRate(p) : i0;
  const periods = [];
  for (let t = 0; t < T; t++) {
    const sv = {};
    for (const [k, v] of Object.entries(shockPaths)) sv[k] = v[t];
    const s = makeShocks(sv);
    let res;
    if (mode === "flexible") {
      res = solveOpenExpanded(p, s, iPrev);
    } else {
      if (p.rho_smooth) {
        throw new Error("El suavizado ρ solo está definido con regla de Taylor y tipo de cambio flexible");
      }
      res = solve(p, s, mode);
    }
    periods.push(res);
    iPrev = res.i;
  }
  const series = {};
  for (const k of SERIES) {
    const vals = periods.filter((r) => k in r).map((r) => r[k]);
    if (vals.length === T) series[k] = vals;
  }
  const notices = new Map();
  periods.forEach((r, t) => {
    for (const n of r.notices) {
      if (!notices.has(n.code)) notices.set(n.code, { ...n, periods: [] });
      notices.get(n.code).periods.push(t);
    }
  });
  const components = {};
  for (const k of Object.keys(periods[0].components)) {
    components[k] = periods.map((r) => r.components[k] ?? 0.0);
  }
  const demand = {};
  for (const k of Object.keys(periods[0].demand)) demand[k] = periods.map((r) => r.demand[k]);
  return { T, mode, series, components, demand, notices: [...notices.values()], periods };
}
