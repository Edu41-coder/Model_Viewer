// Catálogo de gráficos de las secciones 1 (abierta) y 2 (cerrada), etapa 8.
// Fig. 4 y 1 (gap por shock), Fig. 6 (gap por demanda), niveles, precios relativos (22', 23'),
// regla de Taylor (25), EML (Fig. 7 y mapa de (35)), barrido, multiplicadores y restricciones.
import { emlMap, MULTIPLIER_SHOCKS, multipliers, nxQLine, sweep, taylorCurve } from "../../engine/analysis.js";
import { solve } from "../../engine/model.js";
import { PARAM_NAMES, SHOCK_NAMES, withParams } from "../../engine/params.js";
import { displayScale, escapeHtml, flowConv, fmtNum, levelConv, rateConv, rerConv } from "../format.js";
import { AXIS, baseLayout, draw, eqMarker, lineStyle, solveScenarios } from "../plot.js";
import { SCENARIO_STYLES } from "../store.js";

// Orden categórico fijo (nunca cíclico); el gris neutro cierra la serie de 7.
const CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2", "#7a828c"];

const COMPONENT_LABEL = {
  expectations: "Expectativas de inflación", supply: "Oferta", fiscal: "Fiscal",
  monetary: "Monetaria discrecional", efp_domestic: "efp: vía tasa de interés",
  efp_exchange: "efp: vía tipo de cambio", efp: "Presiones financieras externas (efp)",
  terms_of_trade: "Términos de intercambio", private_demand: "Demanda privada autónoma (dd_c, dd_i)",
  smoothing: "Suavizado de tasas (ρ · i_{t−1})",
};
const COMPONENT_ORDER = ["expectations", "supply", "fiscal", "private_demand", "monetary", "smoothing", "efp_domestic", "efp_exchange", "efp",
  "terms_of_trade"];
// Color fijo por componente (el color sigue a la entidad, no a su posición). efp (modo fijo) y
// efp_domestic (flexible) nunca coinciden, así que comparten color.
const COMPONENT_COLOR = {
  expectations: "#257de0", supply: "#f47230", fiscal: "#00b894", private_demand: "#8c5a2b", monetary: "#f2a600",
  smoothing: "#2b9bb0", efp_domestic: "#ee7fac", efp: "#ee7fac", efp_exchange: "#6a4ce2", terms_of_trade: "#7a828c",
};
const MODE_LABEL = { flexible: "tipo de cambio flexible", fixed: "tipo de cambio fijo", closed: "economía cerrada" };
const ENDO_LABEL = { gap: "Brecha de producto", pi: "Inflación π", r: "Tasa real r", i: "Tasa nominal i",
  q: "Tipo de cambio real q", nx_ratio: "Exportaciones netas / Y^P" };

function title(text) {
  return { text, font: { size: 14 }, x: 0.01 };
}

function okList(sol) {
  return sol.list.filter((s) => !s.error);
}

/** Etiqueta corta del escenario para ejes de categorías (el nombre completo va en el tooltip). */
function short(s) {
  return SCENARIO_STYLES[s.k].label;
}

/** Escala y unidad de una variable endógena para ejes y tablas. */
function endoConv(name, units) {
  if (["pi", "r", "i"].includes(name)) return rateConv(units);
  if (name === "q") return rerConv(units);
  return { f: (v) => v * 100, suffix: " %", axis: name === "gap" ? "% de Y^P" : "% de Y^P", d: 2 };
}

function noteEl(chartEl, html) {
  window.Plotly.purge(chartEl);
  chartEl.innerHTML = `<p class="muted" style="margin:1rem">${html}</p>`;
}

// ------------------------------------------------------------------ Fig. 4 / Fig. 1

export function chartGapShock(el, sol, mode) {
  const ok = okList(sol);
  const names = ok.map(short);
  const full = ok.map((s) => s.name);
  // orden del paper; las claves que no estén en la lista van al final (la suma siempre = gap)
  const present = [...new Set(ok.flatMap((s) => Object.keys(s.res.components || {})))];
  // se omiten los componentes nulos en todos los escenarios (no aportan nada a la barra)
  const nonzero = (k) => ok.some((s) => Math.abs(s.res.components[k] ?? 0) > 1e-12);
  const keys = [...COMPONENT_ORDER.filter((k) => present.includes(k)), ...present.filter((k) => !COMPONENT_ORDER.includes(k))]
    .filter(nonzero);
  const traces = keys.map((k) => ({
    type: "bar", name: COMPONENT_LABEL[k] || k, x: names, y: ok.map((s) => (s.res.components[k] ?? 0) * 100),
    marker: { color: COMPONENT_COLOR[k] || "#191919", line: { color: "#ffffff", width: 1 } }, customdata: full,
    hovertemplate: `${escapeHtml(COMPONENT_LABEL[k] || k)}<br>%{customdata}: %{y:.3f} p.p.<extra></extra>`,
  }));
  traces.push({ type: "scatter", mode: "markers", name: "Gap total", x: names, y: ok.map((s) => s.res.gap * 100),
    marker: { symbol: "diamond", size: 11, color: "#191919", line: { color: "#ffffff", width: 2 } }, customdata: full,
    hovertemplate: "Gap total<br>%{customdata}: %{y:.3f} %<extra></extra>" });
  draw(el, traces, baseLayout({
    title: title(`Gap por shock (${mode === "closed" ? "Fig. 1" : "Fig. 4"}) — ${MODE_LABEL[mode]}`),
    barmode: "relative", hovermode: "closest",
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "Contribución al gap (p.p. de Y^P)" }, zeroline: true },
  }));
}

// ------------------------------------------------------------------ Fig. 6 (demanda)

export function chartGapDemand(el, sol, mode, units) {
  const ok = okList(sol);
  const names = ok.map(short);
  const full = ok.map((s) => s.name);
  const fc = flowConv(units, sol.p.Y_P);
  // contribución al gap de cada componente; las importaciones restan (−ΔIM)
  const parts = mode === "closed"
    ? [["C", "Consumo C", 1], ["I", "Inversión I", 1], ["G", "Gasto público G", 1]]
    : [["C", "Consumo C", 1], ["I", "Inversión I", 1], ["G", "Gasto público G", 1], ["X", "Exportaciones X", 1],
      ["IM", "Importaciones (−IM)", -1]];
  const traces = parts.map(([k, lab, sg], j) => ({
    type: "bar", name: lab, x: names, y: ok.map((s) => fc.f(sg * (s.res.demand[k] ?? 0))),
    marker: { color: CAT[j], line: { color: "#ffffff", width: 1 } }, customdata: full,
    hovertemplate: `${lab}<br>%{customdata}: %{y:,.3f}${fc.suffix}<extra></extra>`,
  }));
  traces.push({ type: "scatter", mode: "markers", name: "Gap total", x: names, y: ok.map((s) => fc.f(s.res.gap)),
    marker: { symbol: "diamond", size: 11, color: "#191919", line: { color: "#ffffff", width: 2 } }, customdata: full,
    hovertemplate: `Gap total<br>%{customdata}: %{y:,.3f}${fc.suffix}<extra></extra>` });
  draw(el, traces, baseLayout({
    title: title(`Gap por componente de la demanda${mode === "closed" ? "" : " (Fig. 6)"} — ${MODE_LABEL[mode]}`),
    barmode: "relative", hovermode: "closest",
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Contribución al gap (${fc.axis})` }, zeroline: true },
  }));
}

// ------------------------------------------------------------------ niveles

export function chartLevels(el, sol, mode, units) {
  const ok = okList(sol);
  const lc = levelConv(units);
  const vars = mode === "closed" ? ["Y", "C", "I", "G"] : ["Y", "C", "I", "G", "X", "IM"];
  const traces = ok.map((s) => ({
    type: "bar", name: s.name, x: vars, y: vars.map((v) => lc.f(s.res[v])),
    marker: { color: SCENARIO_STYLES[s.k].color, line: { color: "#ffffff", width: 1 } },
    hovertemplate: `${escapeHtml(s.name)}<br>%{x}: %{y:,.3f}${lc.suffix}<extra></extra>`,
  }));
  draw(el, traces, baseLayout({
    title: title(`Niveles de la demanda — ${MODE_LABEL[mode]} (escala Y^P = ${fmtNum(sol.p.Y_P, 2)})`),
    barmode: "group", bargap: 0.25, bargroupgap: 0.08, barcornerradius: 4, hovermode: "closest",
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Nivel (${lc.axis})` } },
  }));
}

// ------------------------------------------------------------------ precios relativos (22', 23')

// Los precios relativos se muestran siempre en % de desviación (no como índice).
export function chartRelPrices(el, sol, mode) {
  const ok = okList(sol);
  // q = (r̄ − r) + efp (q̄ = 0); rpx y rpim añaden el efecto de los términos de intercambio.
  const groups = [["rpx", "rpx (22')"], ["rpim", "rpim (23')"], ["q", "q"]];
  const x0 = [], x1 = [];
  for (const [, g] of groups) for (const s of ok) { x0.push(g); x1.push(short(s)); }
  const full = groups.flatMap(() => ok.map((s) => s.name));
  const get = (s, g, part) => {
    if (g === "q") return part === "tt" ? 0 : s.res.rel_prices.rpx[part];
    return s.res.rel_prices[g][part];
  };
  const parts = [["domestic", "Factores internos (r̄ − r)"], ["efp", "Presiones financieras externas (efp)"],
    ["tt", "Términos de intercambio"]];
  const traces = parts.map(([part, lab], j) => ({
    type: "bar", name: lab, x: [x0, x1],
    y: groups.flatMap(([g]) => ok.map((s) => get(s, g, part) * 100)),
    marker: { color: CAT[j], line: { color: "#ffffff", width: 1 } }, customdata: full,
    hovertemplate: `${lab}<br>%{customdata}: %{y:.3f} %<extra></extra>`,
  }));
  traces.push({ type: "scatter", mode: "markers", name: "Total", x: [x0, x1],
    y: groups.flatMap(([g]) => ok.map((s) => (g === "q" ? s.res.q : s.res[g]) * 100)),
    marker: { symbol: "diamond", size: 10, color: "#191919", line: { color: "#ffffff", width: 2 } }, customdata: full,
    hovertemplate: "Total<br>%{customdata}: %{y:.3f} %<extra></extra>" });
  draw(el, traces, baseLayout({
    title: title(`rpx, rpim y q: factores internos y externos (22', 23')`),
    barmode: "relative", hovermode: "closest",
    xaxis: { ...AXIS, type: "multicategory", tickangle: 0 },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "Desviación (%)" }, zeroline: true },
  }));
}

// ------------------------------------------------------------------ regla de Taylor (25)

export function chartTaylor(el, sol, mode, units) {
  if (mode === "fixed") {
    noteEl(el, "Con tipo de cambio fijo no hay regla de Taylor: la tasa de interés sigue a la externa " +
      "(paridad) y la política monetaria es exógena (D-06).");
    return;
  }
  const ok = okList(sol);
  const rc = rateConv(units);
  const pis = ok.map((s) => s.res.pi);
  const lo = Math.min(sol.p.pi_star - 0.03, ...pis.map((x) => x - 0.02));
  const hi = Math.max(sol.p.pi_star + 0.03, ...pis.map((x) => x + 0.02));
  const grid = Array.from({ length: 31 }, (_, i) => lo + (hi - lo) * i / 30);
  const traces = [];
  for (const s of ok) {
    const c = taylorCurve(sol.p, mode === "closed" ? { ...s.shocks, efp: 0, r_ext_dev: 0, rp_dev: 0 } : s.shocks,
      s.res.gap, grid);
    traces.push({ x: c.pi.map(rc.f), y: c.i.map(rc.f), mode: "lines", line: lineStyle(s.k), name: s.name,
      legendgroup: `s${s.k}`,
      hovertemplate: `${escapeHtml(s.name)} (gap ${fmtNum(s.res.gap * 100, 2)} %)<br>π %{x:.2f}${rc.suffix}<br>i %{y:.2f}${rc.suffix}<extra></extra>` });
    traces.push({ x: [rc.f(s.res.pi)], y: [rc.f(s.res.i)], mode: "markers", marker: eqMarker(s.k), showlegend: false,
      legendgroup: `s${s.k}`, hovertemplate: `Equilibrio · ${escapeHtml(s.name)}<br>π %{x:.2f}${rc.suffix}<br>i %{y:.2f}${rc.suffix}<extra></extra>` });
  }
  const smooth = sol.p.rho_smooth ? " · sin el término de suavizado ρ" : "";
  draw(el, traces, baseLayout({
    title: title(`Regla de Taylor (${mode === "closed" ? "10" : "25"}): i frente a π, dado el gap de cada escenario${smooth}`),
    xaxis: { ...AXIS, title: { ...AXIS.title, text: `Inflación π (${rc.axis})` } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Tasa nominal i (${rc.axis})` } },
  }));
}

// ------------------------------------------------------------------ EML (Fig. 7)

/** Busca, variando η_nx (= η_x − η_im), un calibrado en el que el signo de la EML se invierta (D-28). */
function emlCounterpart(p) {
  const base = solve(p, {}, "flexible").coeffs.eml;
  const etaNx = p.eta_x - p.eta_im;
  const candidates = base > 0
    ? Array.from({ length: 40 }, (_, i) => etaNx * (1 - (i + 1) / 40))          // hacia η_nx = 0
    : Array.from({ length: 60 }, (_, i) => etaNx + 0.1 * (i + 1) + etaNx * i / 10);
  // primer calibrado con el signo contrario y al menos la mitad de intensidad (si no, el más intenso)
  let best = null;
  for (const enx of candidates) {
    const q = withParams(p, { eta_x: p.eta_im + enx });
    const v = solve(q, {}, "flexible").coeffs.eml;
    if (Math.sign(v) === Math.sign(base) || v === 0) continue;
    if (Math.abs(v) >= 0.5 * Math.abs(base)) return { p: q, eml: v, eta_nx: enx };
    if (!best || Math.abs(v) > Math.abs(best.eml)) best = { p: q, eml: v, eta_nx: enx };
  }
  return best;
}

export function chartEml(el, sol, mode, units) {
  if (mode !== "flexible") {
    noteEl(el, mode === "fixed"
      ? "La condición de Marshall-Lerner ampliada (35) analiza una relajación monetaria discrecional, que no existe con tipo de cambio fijo."
      : "La condición EML (35) solo tiene sentido en la economía abierta.");
    return;
  }
  const p = sol.p;
  const baseShocks = okList(sol)[0]?.shocks || {};
  const qc = rerConv(units);
  const fc = flowConv(units, p.Y_P);
  const own = { p, eml: solve(p, baseShocks, "flexible").coeffs.eml, eta_nx: p.eta_x - p.eta_im };
  const other = emlCounterpart(p);
  const panels = own.eml > 0 ? [own, other] : [other, own];
  const traces = [];
  const ann = [];
  const DISC = -0.02;
  panels.forEach((pp, j) => {
    const ax = j === 0 ? "" : "2";
    if (!pp) {
      ann.push({ xref: "x2 domain", yref: "y2 domain", x: 0.5, y: 0.5, showarrow: false,
        text: "No se encontró un calibrado<br>con el signo contrario" });
      return;
    }
    const cases = [["Base", baseShocks, 0], [`r^DISC = −2 %`, { ...baseShocks, r_disc: (baseShocks.r_disc || 0) + DISC }, 1]];
    const sols = cases.map(([, s]) => solve(pp.p, s, "flexible"));
    const qs = sols.map((r) => r.q);
    const lo = Math.min(-0.04, ...qs.map((q) => q - 0.03)), hi = Math.max(0.04, ...qs.map((q) => q + 0.03));
    const grid = Array.from({ length: 31 }, (_, i) => lo + (hi - lo) * i / 30);
    cases.forEach(([lab, s, k], c) => {
      const line = nxQLine(pp.p, s, sols[c].gap, grid);
      const st = { color: "#f2a600", width: 2, dash: k === 0 ? "solid" : "dot" };
      traces.push({ x: line.nx_ratio.map(fc.f), y: grid.map(qc.f), xaxis: `x${ax}`, yaxis: `y${ax}`, mode: "lines",
        line: st, name: lab, legendgroup: lab, showlegend: j === 0,
        hovertemplate: `${lab}<br>NX %{x:.3f}${fc.suffix}<br>q %{y:.2f}${qc.suffix}<extra></extra>` });
      traces.push({ x: [fc.f(sols[c].nx_ratio)], y: [qc.f(sols[c].q)], xaxis: `x${ax}`, yaxis: `y${ax}`, mode: "markers",
        marker: { size: 10, color: k === 0 ? "#191919" : "#257de0", line: { color: "#ffffff", width: 2 } },
        showlegend: false, legendgroup: lab,
        hovertemplate: `Equilibrio · ${lab}<br>NX %{x:.3f}${fc.suffix}<br>q %{y:.2f}${qc.suffix}<extra></extra>` });
    });
    const dnx = sols[1].nx_ratio - sols[0].nx_ratio;
    const mine = pp === own ? " (calibración actual)" : " (contraejemplo)";
    ann.push({ xref: `x${ax} domain`, yref: `y${ax} domain`, x: 0, y: 1.02, xanchor: "left", yanchor: "bottom",
      showarrow: false, align: "left", font: { size: 12 },
      text: `${pp.eml > 0 ? "EML se cumple" : "EML no se cumple"}${mine}<br>η_nx = ${fmtNum(pp.eta_nx, 3)} · EML = ${fmtNum(pp.eml, 3)} · ΔNX = ${fmtNum(dnx * 100, 3)} p.p.` });
  });
  draw(el, traces, baseLayout({
    title: title("Marshall-Lerner ampliada (Fig. 7, ec. 35): relajación r^DISC = −2 %"),
    grid: { rows: 1, columns: 2, pattern: "independent", xgap: 0.12 },
    margin: { l: 60, r: 24, t: 80, b: 78 },
    xaxis: { ...AXIS, title: { ...AXIS.title, text: `NX (${fc.axis})` } },
    xaxis2: { ...AXIS, title: { ...AXIS.title, text: `NX (${fc.axis})` } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: units.rer === "pct" ? "q (% de desviación)" : "q (índice, base 100)" } },
    yaxis2: { ...AXIS },
    annotations: ann,
  }));
}

let emlCache = { key: null, m: null };

export function chartEmlMap(el, sol, mode) {
  if (mode !== "flexible") {
    noteEl(el, "El mapa de la condición EML (35) se calcula con tipo de cambio flexible.");
    return;
  }
  const p = sol.p;
  const enx0 = p.eta_x - p.eta_im;
  const enxMax = Math.max(2, 2 * enx0), imMax = Math.max(1, 2 * p.im_cyc);
  const enx = Array.from({ length: 31 }, (_, i) => enxMax * i / 30);
  const imc = Array.from({ length: 31 }, (_, i) => imMax * i / 30);
  // El mapa solo depende de los parámetros (no de los shocks): se reutiliza mientras no cambien
  // (etapa 12: 961 equilibrios; al mover un shock no se recalcula).
  const key = JSON.stringify(p);
  if (emlCache.key !== key) emlCache = { key, m: emlMap(p, enx, imc) };
  const m = emlCache.m;
  const z = m.eml;
  const amp = Math.max(1e-9, ...z.flat().filter(Number.isFinite).map(Math.abs));
  draw(el, [
    { type: "heatmap", x: enx, y: imc, z, zmid: 0, zmin: -amp, zmax: amp,
      colorscale: [[0, "#f47230"], [0.5, "#f2f2f2"], [1, "#257de0"]],
      colorbar: { thickness: 12, tickvals: [-amp, 0, amp], ticktext: ["la empeora", "0", "la mejora"],
        title: { text: "Relajación →<br>balanza", side: "top", font: { size: 11 } } },
      hovertemplate: "η_nx %{x:.3f}<br>im_cyc %{y:.3f}<br>EML %{z:.4f}<extra></extra>" },
    { type: "contour", x: enx, y: imc, z, showscale: false, hoverinfo: "skip",
      contours: { start: 0, end: 0, size: 1, coloring: "none" }, line: { color: "#191919", width: 2 }, name: "EML = 0" },
    { x: [enx0], y: [p.im_cyc], mode: "markers", name: "Calibración actual",
      marker: { size: 12, color: "#191919", symbol: "x", line: { color: "#ffffff", width: 1 } },
      hovertemplate: "Actual<br>η_nx %{x:.3f}<br>im_cyc %{y:.3f}<extra></extra>" },
  ], baseLayout({
    title: title("Regiones de la condición EML (35); línea negra: EML = 0"),
    xaxis: { ...AXIS, title: { ...AXIS.title, text: "η_nx = η_x − η_im" } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "Propensión cíclica a importar im_cyc" } },
    showlegend: false,
  }));
}

// ------------------------------------------------------------------ barrido de estática comparativa

export const SWEEP_OUTPUTS = ["gap", "pi", "r", "i", "q", "nx_ratio"];

export function sweepTargets(ctx, mode) {
  const params = PARAM_NAMES.filter((n) => !["Y_P", "pi_ext_bar", "tau_cyc"].includes(n))
    .map((n) => [n, `${ctx.symbols.params[n]?.label || n} (${n})`, "param"]);
  const shocks = (mode === "closed" ? ["gp", "tp", "ss", "pie_gap", "r_disc"] : SHOCK_NAMES)
    .map((n) => [n, `Shock: ${ctx.symbols.shocks[n]?.label || n} (${n})`, "shock"]);
  return [...shocks, ...params];
}

export function defaultSweepRange(name, p) {
  if (SHOCK_NAMES.includes(name)) return [-0.04, 0.04];
  const v = p[name] ?? 0;
  const span = Math.max(Math.abs(v) * 0.75, 0.05);
  return [v - span, v + span];
}

export function chartSweep(el, sol, mode, units, state, panel, ctx) {
  const o = panel.opts || {};
  const name = o.sweep_param || "gp";
  const out = SWEEP_OUTPUTS.includes(o.sweep_out) ? o.sweep_out : "gap";
  if (mode === "closed" && ["q", "nx_ratio"].includes(out)) {
    noteEl(el, "La economía cerrada no tiene tipo de cambio ni exportaciones netas: elige otra variable.");
    return;
  }
  const [dlo, dhi] = defaultSweepRange(name, sol.p);
  const lo = Number.isFinite(o.sweep_lo) ? o.sweep_lo : dlo, hi = Number.isFinite(o.sweep_hi) ? o.sweep_hi : dhi;
  const isShock = SHOCK_NAMES.includes(name);
  const kind = isShock ? ctx.symbols.shocks[name]?.kind : ctx.symbols.params[name]?.kind;
  const xs = displayScale(kind);
  const vals = Array.from({ length: 41 }, (_, i) => lo + (hi - lo) * i / 40);
  const yc = endoConv(out, units);
  const traces = [];
  for (const s of okList(sol)) {
    let sw;
    try { sw = sweep(sol.p, s.shocks, mode, name, vals, [out]); } catch (e) { noteEl(el, escapeHtml(e.message)); return; }
    traces.push({ x: vals.map((v) => v * xs), y: sw[out].map(yc.f), mode: "lines", line: lineStyle(s.k), name: s.name,
      legendgroup: `s${s.k}`, hovertemplate: `${escapeHtml(s.name)}<br>${name} = %{x:.4g}<br>${ENDO_LABEL[out]}: %{y:.3f}${yc.suffix}<extra></extra>` });
    const cur = isShock ? (s.shocks[name] ?? 0) : sol.p[name];
    if (cur >= Math.min(lo, hi) && cur <= Math.max(lo, hi)) {
      traces.push({ x: [cur * xs], y: [yc.f(s.res[out])], mode: "markers", marker: eqMarker(s.k), showlegend: false,
        legendgroup: `s${s.k}`, hovertemplate: `Valor actual · ${escapeHtml(s.name)}<br>%{x:.4g} → %{y:.3f}${yc.suffix}<extra></extra>` });
    }
  }
  const lab = isShock ? ctx.symbols.shocks[name]?.label : ctx.symbols.params[name]?.label;
  draw(el, traces, baseLayout({
    title: title(`Estática comparativa: ${ENDO_LABEL[out]} frente a ${lab || name} — ${MODE_LABEL[mode]}`),
    xaxis: { ...AXIS, title: { ...AXIS.title, text: `${lab || name} (${name}${xs === 100 ? ", %" : ""})` } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `${ENDO_LABEL[out]} (${yc.axis})` } },
  }));
}

// ------------------------------------------------------------------ multiplicadores

export function chartMultipliers(el, sol, mode, units, state, panel, ctx) {
  const outs = mode === "closed" ? ["gap", "pi", "r", "i"] : ["gap", "pi", "r", "i", "q", "nx_ratio"];
  let m;
  try { m = multipliers(sol.p, mode, outs); } catch (e) { noteEl(el, escapeHtml(e.message)); return; }
  const shocks = MULTIPLIER_SHOCKS[mode];
  const amp = Math.max(1e-12, ...shocks.flatMap((s) => outs.map((o) => Math.abs(m[s][o] ?? 0))));
  const cell = (v) => {
    if (!Number.isFinite(v)) return "<td>—</td>";
    const a = Math.min(1, Math.abs(v) / amp) * 0.35;
    const bg = v >= 0 ? `rgba(37,125,224,${a.toFixed(3)})` : `rgba(244,114,48,${a.toFixed(3)})`;
    return `<td style="background:${bg}">${fmtNum(v, 3)}</td>`;
  };
  window.Plotly.purge(el);
  el.innerHTML = `<div class="table-scroll"><table class="data compact"><thead><tr><th>Shock de 1 p.p. (de Y^P o de tasa)</th>${
    outs.map((o) => `<th>${ENDO_LABEL[o]}</th>`).join("")}</tr></thead><tbody>${
    shocks.map((s) => `<tr><td>${escapeHtml(ctx.symbols.shocks[s]?.label || s)} <code>${s}</code></td>${
      outs.map((o) => cell(m[s][o])).join("")}</tr>`).join("")}</tbody></table></div>
    <p class="muted" style="margin:.3rem .6rem;font-size:.78rem">Multiplicadores — ${MODE_LABEL[mode]}: variación de cada variable
    (en p.p.; q en % de desviación) por un shock de +1 p.p. El modelo es lineal, así que valen para cualquier tamaño.
    Azul = efecto positivo; naranja = negativo; la intensidad es proporcional al tamaño.</p>`;
}

// ------------------------------------------------------------------ panel de restricciones

const CHECKS = {
  common: [
    ["sigma_cyc_range", "0 < σ_cyc < 1 (propensión marginal a consumir entre 0 y 1)", "6b", (p) => p.sigma_cyc],
    ["phi_Ir_sign", "φ_Ir < 0 (la inversión cae si sube r)", "2, 7", (p) => p.phi_Ir],
    ["eta_sign", "η > 0 (oferta con pendiente positiva)", "11", (p) => p.eta],
    ["long_run_identity", "c + ψ + γ + x − im = 1 (identidad de largo plazo)", "52, D-12",
      (p) => p.c_lr + p.psi + p.gamma + p.x - p.im],
    ["den_sign", "den < 0 (la IS corta a la RR desde arriba)", "14, 29, 31", (p, c) => c.den],
    ["coherence_real", "b_RRgap/den + 1 > 0 (una relajación baja la tasa real)", "31, nota 6",
      (p, c) => ("d_r_d_disc" in c ? c.d_r_d_disc : c.b_RRgap / c.den + 1)],
    ["coherence_nominal", "Una relajación baja la tasa nominal", "nota 6, D-18",
      (p, c) => ("d_i_d_disc" in c ? c.d_i_d_disc : p.beta_pi / (p.eta * c.den) + p.beta_gap / c.den + 1)],
  ],
  open: [
    ["eta_x_sign", "η_x > 0", "16", (p) => p.eta_x],
    ["eta_im_sign", "η_im < 0 (convención del texto, p. 17)", "18", (p) => p.eta_im],
    ["im_cyc_sign", "im_cyc ≥ 0", "18", (p) => p.im_cyc],
    ["marshall_lerner", "Marshall-Lerner estrecha: η_nx = η_x − η_im > 0", "28", (p) => p.eta_x - p.eta_im],
    ["D_sign", "φ_Ir − η_nx < 0 (la demanda cae si sube r)", "24", (p) => p.phi_Ir - (p.eta_x - p.eta_im)],
    ["efp_net_effect", "|η_nx / (φ_Ir − η_nx)| < 1", "p. 22", (p) => (p.eta_x - p.eta_im) / (p.phi_Ir - (p.eta_x - p.eta_im))],
    ["eml", "EML: una relajación mejora la balanza (> 0)", "35, D-10", (p, c) => c.eml],
  ],
  fixed: [
    ["den_fixed_sign", "Denominador del equilibrio con tipo fijo > 0", "D-06", () => NaN],
  ],
  expanded: [
    ["rho_range", "0 ≤ ρ < 1", "A4", (p) => p.rho_smooth],
    ["dynamic_unstable", "|λ| < 1 (dinámica estable con suavizado)", "A4–A6, D-20", (p, c) => c.lambda],
    ["dynamic_oscillating", "λ ≥ 0 (sin oscilaciones)", "A4–A6, D-20", (p, c) => c.lambda],
  ],
};

export function chartConstraints(el, sol, mode) {
  let base;
  try { base = solve(sol.p, {}, mode); } catch (e) { noteEl(el, escapeHtml(e.message)); return; }
  const flagged = new Map(base.notices.map((n) => [n.code, n]));
  const scenarioFlags = new Map();
  for (const s of okList(sol)) for (const n of s.res.notices) {
    if (!scenarioFlags.has(n.code)) scenarioFlags.set(n.code, []);
    scenarioFlags.get(n.code).push(s.name);
  }
  const expanded = base.coeffs && "lambda" in base.coeffs;
  const groups = [...CHECKS.common];
  if (mode !== "closed") groups.push(...CHECKS.open.filter(([code]) => mode === "flexible" || !["D_sign", "efp_net_effect", "eml"].includes(code)));
  if (mode === "fixed") groups.push(...CHECKS.fixed);
  if (mode === "flexible" && expanded) groups.push(...CHECKS.expanded);
  const rows = groups.map(([code, cond, ref, fn]) => {
    const n = flagged.get(code);
    let v = n?.value;
    if (v === null || v === undefined) { try { v = fn(sol.p, base.coeffs || {}); } catch { v = NaN; } }
    const where = scenarioFlags.get(code);
    const st = n ? (n.severity === "info" ? "info" : "warning") : (where ? "warning" : "ok");
    const badge = st === "ok" ? '<span class="badge ok">✓ se cumple</span>'
      : st === "info" ? '<span class="badge info">ⓘ informativo</span>' : '<span class="badge warn">⚠ no se cumple</span>';
    return `<tr><td>${badge}</td><td class="wrap">${escapeHtml(cond)}${n ? `<br><span class="muted">${escapeHtml(n.message)}</span>` : ""}${
      !n && where ? `<br><span class="muted">Solo en: ${escapeHtml(where.join(", "))}</span>` : ""}</td>
      <td>${Number.isFinite(v) ? fmtNum(v, 4) : "—"}</td><td>${escapeHtml(ref)}</td></tr>`;
  });
  window.Plotly.purge(el);
  el.innerHTML = `<div class="table-scroll"><table class="data compact constraints"><thead><tr><th>Estado</th><th>Condición</th><th>Valor</th><th>Ec. / ref.</th></tr></thead>
    <tbody>${rows.join("")}</tbody></table></div>
    <p class="muted" style="margin:.3rem .6rem;font-size:.78rem">Restricciones del modelo — ${MODE_LABEL[mode]}${expanded ? " (modelo ampliado)" : ""}.
    Se avisa sin bloquear (D-09): el cálculo sigue aunque una condición falle.</p>`;
}

// ------------------------------------------------------------------ comparación cerrada / abierta

export function chartCompare(el, sol, mode, units, state) {
  const rc = rateConv(units);
  const open = solveScenarios(state, "flexible");
  const ok = okList(sol).filter((s) => open.list.find((o) => o.k === s.k && !o.error));
  const vars = [["gap", "Brecha de producto (%)", (v) => v * 100], ["pi", `Inflación π (${rc.axis})`, rc.f],
    ["r", `Tasa real r (${rc.axis})`, rc.f]];
  const traces = [];
  const layout = baseLayout({
    title: title("Cerrada frente a abierta (flexible), con los mismos shocks"),
    grid: { rows: 1, columns: 3, pattern: "independent", xgap: 0.1 }, barmode: "group", annotations: [],
    margin: { l: 50, r: 20, t: 70, b: 78 }, hovermode: "closest",
  });
  vars.forEach(([v, lab, f], j) => {
    const ax = j === 0 ? "" : String(j + 1);
    const names = ok.map(short);
    traces.push({ type: "bar", name: "Cerrada", x: names, y: ok.map((s) => f(s.res[v])), xaxis: `x${ax}`, yaxis: `y${ax}`,
      marker: { color: "#7a828c", line: { color: "#ffffff", width: 1 } }, legendgroup: "c", showlegend: j === 0,
      hovertemplate: `Cerrada · %{x}<br>${lab}: %{y:.3f}<extra></extra>` });
    traces.push({ type: "bar", name: "Abierta", x: names, y: ok.map((s) => f(open.list.find((o) => o.k === s.k).res[v])),
      xaxis: `x${ax}`, yaxis: `y${ax}`, marker: { color: "#257de0", line: { color: "#ffffff", width: 1 } },
      legendgroup: "o", showlegend: j === 0, hovertemplate: `Abierta · %{x}<br>${lab}: %{y:.3f}<extra></extra>` });
    layout[`xaxis${ax}`] = { ...AXIS, tickangle: 0 };
    layout[`yaxis${ax}`] = { ...AXIS, zeroline: true };
    layout.annotations.push({ xref: `x${ax} domain`, yref: `y${ax} domain`, x: 0, y: 1.03, xanchor: "left",
      yanchor: "bottom", showarrow: false, font: { size: 12 }, text: lab });
  });
  draw(el, traces, layout);
}
