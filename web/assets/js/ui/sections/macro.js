// Secciones 1 (economía abierta, modos flexible/fijo) y 2 (economía cerrada).
// Gráficos de la etapa 7: IS/RR, Phillips, NX frente a q (Fig. 5) y tabla de resultados.
import { isRrCurves, nxQLine, phillipsCurve } from "../../engine/analysis.js";
import { flowConv, fmtNum, levelConv, rateConv, rerConv } from "../format.js";
import { AXIS, baseLayout, collectNotices, draw, eqMarker, gapGrid, lineStyle, solveScenarios } from "../plot.js";
import { displayScale } from "../format.js";
import {
  chartCompare, chartConstraints, chartEml, chartEmlMap, chartGapDemand, chartGapShock, chartLevels, chartMultipliers,
  chartRelPrices, chartSweep, chartTaylor, defaultSweepRange, SWEEP_OUTPUTS, sweepTargets,
} from "./macro_charts.js";
import { SHOCK_NAMES, makeParams } from "../../engine/params.js";
import { chartBop, chartExtDebt, chartFiscalCb, chartRisk, chartRiskProb } from "./accounts_charts.js";

const CHART_FN = {
  isrr: chartIsRr, phillips: chartPhillips, nxq: chartNxQ, summary: chartSummary,
  gapshock: chartGapShock, gapdemand: chartGapDemand, levels: chartLevels, relprices: chartRelPrices,
  taylor: chartTaylor, eml: chartEml, emlmap: chartEmlMap, sweep: chartSweep, multipliers: chartMultipliers,
  constraints: chartConstraints, compare: chartCompare,
  bop: chartBop, extdebt: chartExtDebt, fiscalcb: chartFiscalCb, risk: chartRisk, riskprob: chartRiskProb,
};
const OUT_LABEL = { gap: "Brecha de producto", pi: "Inflación π", r: "Tasa real r", i: "Tasa nominal i",
  q: "Tipo de cambio real q", nx_ratio: "Exportaciones netas / Y^P" };

/** Controles del barrido: qué se barre, qué se mide y en qué rango (guardado en el panel). */
function sweepControls(view, mode) {
  const { state, store, ctx, controlsEl, index, panel } = view;
  const o = panel.opts || {};
  const targets = sweepTargets(ctx, mode);
  const name = targets.some(([n]) => n === o.sweep_param) ? o.sweep_param : "gp";
  const setOpt = (patch, soft = true) => store.update((d) => {
    d.panels[index].opts = { ...(d.panels[index].opts || {}), ...patch };
  }, { soft });
  const fs = document.createElement("fieldset");
  fs.innerHTML = "<legend>Barrido de estática comparativa (cada escenario con sus shocks)</legend>";
  const tSel = document.createElement("select");
  tSel.setAttribute("aria-label", "Parámetro o shock que se barre");
  for (const [n, lab] of targets) tSel.append(new Option(lab, n));
  tSel.value = name;
  tSel.addEventListener("change", () => setOpt({ sweep_param: tSel.value, sweep_lo: null, sweep_hi: null }, false));
  const oSel = document.createElement("select");
  oSel.setAttribute("aria-label", "Variable endógena");
  for (const v of SWEEP_OUTPUTS.filter((v) => mode !== "closed" || !["q", "nx_ratio"].includes(v))) oSel.append(new Option(OUT_LABEL[v], v));
  oSel.value = SWEEP_OUTPUTS.includes(o.sweep_out) ? o.sweep_out : "gap";
  oSel.addEventListener("change", () => setOpt({ sweep_out: oSel.value }));
  let p;
  try { p = makeParams(state.params); } catch { p = state.params; }
  const kind = SHOCK_NAMES.includes(name) ? ctx.symbols.shocks[name]?.kind : ctx.symbols.params[name]?.kind;
  const sc = displayScale(kind);
  const [dlo, dhi] = defaultSweepRange(name, p);
  const num = (key, def) => {
    const i = document.createElement("input");
    i.type = "number"; i.step = "any"; i.style.width = "6rem";
    i.value = +((Number.isFinite(o[key]) ? o[key] : def) * sc).toPrecision(6);
    i.addEventListener("change", () => { const v = Number(i.value) / sc; if (Number.isFinite(v)) setOpt({ [key]: v }); });
    return i;
  };
  const lab = (t, el) => { const l = document.createElement("label"); l.append(t, " ", el); return l; };
  const rst = document.createElement("button");
  rst.className = "small"; rst.textContent = "Rango por defecto";
  rst.addEventListener("click", () => setOpt({ sweep_lo: null, sweep_hi: null }, false));
  fs.append(lab("Barrer", tSel), lab("Medir", oSel), lab(`Desde${sc === 100 ? " (%)" : ""}`, num("sweep_lo", dlo)),
    lab("hasta", num("sweep_hi", dhi)), rst);
  controlsEl.append(fs);
}

const MODE_LABEL = { flexible: "tipo de cambio flexible", fixed: "tipo de cambio fijo", closed: "economía cerrada" };

function gapAxis() {
  return { ...AXIS, title: { ...AXIS.title, text: "Brecha de producto, gap (% de Y^P)" }, ticksuffix: " %" };
}

function chartIsRr(el, sol, mode, units, state) {
  const rc = rateConv(units);
  const grid = gapGrid(sol.list);
  const traces = [];
  const ann = [];
  for (const sc of sol.list) {
    if (sc.error) continue;
    const c = isRrCurves(sol.p, sc.shocks, mode, grid);
    const x = grid.map((g) => g * 100);
    const legend = { legendgroup: `s${sc.k}`, name: sc.name };
    traces.push({ x, y: c.IS.map(rc.f), mode: "lines", line: lineStyle(sc.k), ...legend, showlegend: true,
      hovertemplate: `IS · ${sc.name}<br>gap %{x:.2f} %<br>r %{y:.2f}${rc.suffix}<extra></extra>` });
    traces.push({ x, y: c.RR.map(rc.f), mode: "lines", line: lineStyle(sc.k), ...legend, showlegend: false,
      hovertemplate: `${c.labels[1]} · ${sc.name}<br>gap %{x:.2f} %<br>r %{y:.2f}${rc.suffix}<extra></extra>` });
    traces.push({ x: [sc.res.gap * 100], y: [rc.f(sc.res.r)], mode: "markers", marker: eqMarker(sc.k),
      ...legend, showlegend: false,
      hovertemplate: `Equilibrio · ${sc.name}<br>gap %{x:.2f} %<br>r %{y:.2f}${rc.suffix}<extra></extra>` });
    if (sc.k === sol.list[0].k) {          // etiquetas directas solo en el primer escenario visible
      const n = grid.length - 1;
      ann.push({ x: x[n], y: rc.f(c.IS[n]), text: "IS", showarrow: false, xanchor: "left", font: { size: 12 } });
      ann.push({ x: x[n], y: rc.f(c.RR[n]), text: c.labels[1] === "RR" ? "RR" : "Paridad", showarrow: false,
        xanchor: "left", font: { size: 12 } });
    }
  }
  draw(el, traces, baseLayout({
    title: { text: `IS / RR — ${MODE_LABEL[mode]}`, font: { size: 14 }, x: 0.01 },
    xaxis: gapAxis(),
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Tasa de interés real, r (${rc.axis})` } },
    annotations: ann, margin: { l: 60, r: 50, t: 36, b: 48 },
  }));
}

function chartPhillips(el, sol, mode, units) {
  const rc = rateConv(units);
  const grid = gapGrid(sol.list);
  const traces = [];
  for (const sc of sol.list) {
    if (sc.error) continue;
    const c = phillipsCurve(sol.p, sc.shocks, mode, grid);
    traces.push({ x: grid.map((g) => g * 100), y: c.pi.map(rc.f), mode: "lines", line: lineStyle(sc.k),
      name: sc.name, legendgroup: `s${sc.k}`,
      hovertemplate: `${sc.name}<br>gap %{x:.2f} %<br>π %{y:.2f}${rc.suffix}<extra></extra>` });
    traces.push({ x: [sc.res.gap * 100], y: [rc.f(sc.res.pi)], mode: "markers", marker: eqMarker(sc.k),
      legendgroup: `s${sc.k}`, showlegend: false,
      hovertemplate: `Equilibrio · ${sc.name}<br>gap %{x:.2f} %<br>π %{y:.2f}${rc.suffix}<extra></extra>` });
  }
  draw(el, traces, baseLayout({
    title: { text: `Curva de Phillips — ${MODE_LABEL[mode]}`, font: { size: 14 }, x: 0.01 },
    xaxis: gapAxis(),
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Inflación, π (${rc.axis})` } },
  }));
}

function chartNxQ(el, sol, mode, units) {
  const qc = rerConv(units);
  const fc = flowConv(units, sol.p.Y_P);
  const qs = sol.list.filter((s) => !s.error).map((s) => s.res.q);
  const lo = Math.min(-0.04, ...qs.map((q) => q - 0.03));
  const hi = Math.max(0.04, ...qs.map((q) => q + 0.03));
  const grid = Array.from({ length: 31 }, (_, i) => lo + (hi - lo) * i / 30);
  const traces = [];
  for (const sc of sol.list) {
    if (sc.error) continue;
    const c = nxQLine(sol.p, sc.shocks, sc.res.gap, grid);
    traces.push({ x: grid.map(qc.f), y: c.nx_ratio.map(fc.f), mode: "lines", line: lineStyle(sc.k),
      name: sc.name, legendgroup: `s${sc.k}`,
      hovertemplate: `${sc.name}<br>q %{x:.2f}${qc.suffix}<br>NX %{y:.3f}${fc.suffix}<extra></extra>` });
    traces.push({ x: [qc.f(sc.res.q)], y: [fc.f(sc.res.nx_ratio)], mode: "markers", marker: eqMarker(sc.k),
      legendgroup: `s${sc.k}`, showlegend: false,
      hovertemplate: `Equilibrio · ${sc.name}<br>q %{x:.2f}${qc.suffix}<br>NX %{y:.3f}${fc.suffix}<extra></extra>` });
  }
  draw(el, traces, baseLayout({
    title: { text: `Exportaciones netas frente al tipo de cambio real (ec. 30) — ${MODE_LABEL[mode]}`, font: { size: 14 }, x: 0.01 },
    xaxis: { ...AXIS, title: { ...AXIS.title, text: qc.axis } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Exportaciones netas, NX (${fc.axis})` } },
  }));
}

function chartSummary(el, sol, mode, units) {
  const rc = rateConv(units), qc = rerConv(units), lc = levelConv(units);
  const rows = [
    ["Brecha de producto (gap)", (r) => fmtNum(r.gap * 100, 2) + " %"],
    ["Inflación π", (r) => fmtNum(rc.f(r.pi), rc.d) + rc.suffix],
    ["Tasa real r", (r) => fmtNum(rc.f(r.r), rc.d) + rc.suffix],
    ["Tasa nominal i", (r) => fmtNum(rc.f(r.i), rc.d) + rc.suffix],
  ];
  if (mode !== "closed") {
    rows.push(["Tipo de cambio real q", (r) => fmtNum(qc.f(r.q), qc.d) + qc.suffix]);
    rows.push(["Exportaciones netas / Y^P", (r) => fmtNum(r.nx_ratio * 100, 2) + " %"]);
  }
  for (const v of ["Y", "C", "I", "G", ...(mode === "closed" ? [] : ["X", "IM"])]) {
    rows.push([`${v} (nivel)`, (r) => fmtNum(lc.f(r[v]), 2)]);
  }
  const ok = sol.list.filter((s) => !s.error);
  const head = ok.map((s) => `<th><span class="swatch-inline" style="border-top-color:${lineStyle(s.k).color};border-top-style:${s.k === 0 ? "solid" : "dashed"}"></span>${s.name.replace(/</g, "&lt;")}</th>`).join("");
  const body = rows.map(([lab, f]) => `<tr><td>${lab}</td>${ok.map((s) => `<td>${f(s.res)}</td>`).join("")}</tr>`).join("");
  window.Plotly.purge(el);
  el.innerHTML = `<table class="data"><thead><tr><th>Variable (${MODE_LABEL[mode]})</th>${head}</tr></thead><tbody>${body}</tbody></table>
    <p class="muted" style="margin:.3rem .6rem;font-size:.78rem">Niveles en ${units.currency} (escala Y^P = ${fmtNum(ok[0]?.res ? lc.f(sol.p.Y_P) : NaN, 2)}).</p>`;
}

function makeSection(id, label, charts, fixedMode) {
  return {
    id, label, charts,
    modes: fixedMode ? null : [["flexible", "Flexible"], ["fixed", "Fijo"]],
    controls(view) {
      const mode = fixedMode || view.panel.mode || "flexible";
      if (view.panel.chart === "sweep") sweepControls(view, mode);
    },
    draw(view) {
      const { state, panel, chartEl, units, setNotices, ctx } = view;
      const mode = fixedMode || panel.mode || "flexible";
      const sol = solveScenarios(state, mode);
      if (sol.error) { setNotices([{ code: "params", severity: "error", message: sol.error, where: [] }]); return; }
      setNotices(collectNotices(sol.list));
      if (!sol.list.some((s) => !s.error)) { window.Plotly.purge(chartEl); chartEl.innerHTML = ""; return; }
      if (chartEl.querySelector("table, p")) chartEl.innerHTML = "";
      (CHART_FN[panel.chart] || chartIsRr)(chartEl, sol, mode, units, state, panel, ctx);
    },
  };
}

export const openSection = makeSection("open", "1 · Economía abierta", [
  ["isrr", "IS / RR (Fig. 5)"], ["phillips", "Curva de Phillips (Fig. 5)"],
  ["nxq", "NX frente a q (Fig. 5)"], ["gapshock", "Gap por shock (Fig. 4)"],
  ["gapdemand", "Gap por demanda: C, I, G, X, IM (Fig. 6)"], ["levels", "Niveles en unidades monetarias"],
  ["relprices", "rpx, rpim y q: factores internos y externos (22', 23')"], ["taylor", "Regla de Taylor (25)"],
  ["eml", "Marshall-Lerner ampliada (Fig. 7)"], ["emlmap", "Mapa de regiones EML (35)"],
  ["sweep", "Barrido de estática comparativa"], ["multipliers", "Multiplicadores"],
  ["constraints", "Panel de restricciones"], ["summary", "Tabla de resultados"],
  ["bop", "Balanza de pagos (hoja ampliada)"], ["extdebt", "Deuda externa y reservas"],
  ["fiscalcb", "Cuentas fiscales y banco central"], ["risk", "Riesgo externo: valor en riesgo"],
  ["riskprob", "Probabilidad de los shocks externos"],
], null);

export const closedSection = makeSection("closed", "2 · Economía cerrada", [
  ["isrr", "IS / RR (Fig. 2)"], ["phillips", "Curva de Phillips (Fig. 2)"], ["gapshock", "Gap por shock (Fig. 1)"],
  ["gapdemand", "Gap por demanda: C, I, G"], ["levels", "Niveles en unidades monetarias"],
  ["taylor", "Regla de Taylor (10)"], ["compare", "Comparación con la economía abierta"],
  ["sweep", "Barrido de estática comparativa"], ["multipliers", "Multiplicadores"],
  ["constraints", "Panel de restricciones"], ["summary", "Tabla de resultados"],
], "closed");
