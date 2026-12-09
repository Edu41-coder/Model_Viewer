// Sección 5: PIB potencial (país activo, D-31; Bolivia por defecto). Se calcula en Python bajo demanda (web/api/potential.php).
// Vías: A estructural, B inversión del modelo, C estadística (D-21 a D-25).
import { escapeHtml, fmtNum } from "../format.js";
import { AXIS, baseLayout, draw } from "../plot.js";

const API = "api/potential.php";
const METHOD_COLORS = { hp: "#257de0", linear: "#f47230", loglinear: "#00b894", production: "#f2a600",
  kalman: "#6a4ce2" };
const METHOD_DASH = { hp: "solid", linear: "dot", loglinear: "dash", production: "solid", kalman: "dashdot" };
const METHODS = [["hp", "Filtro HP"], ["linear", "Tendencia lineal"], ["loglinear", "Tendencia log-lineal"],
  ["production", "Función de producción"], ["kalman", "Kalman"]];

// resultados compartidos por todos los paneles de esta sección
const cache = { datasets: null, results: { A: null, B: null, C: null }, busy: null, error: null };

async function post(req) {
  const r = await fetch(API, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req) });
  let data;
  try { data = await r.json(); } catch { throw new Error(`Respuesta no válida del servidor (${r.status})`); }
  if (!data.ok) throw new Error(data.error || `Error ${r.status}`);
  return data.result;
}

let datasetsLoading = false;
let datasetsTries = 0;
async function loadDatasets(rerender) {
  // una sola petición a la vez; si falla, se reintenta (hasta 3 veces) en el siguiente dibujado
  if ((cache.datasets && cache.datasets.length) || datasetsLoading || datasetsTries >= 3) return;
  datasetsLoading = true;
  datasetsTries += 1;
  try {
    cache.datasets = (await post({ route: "datasets" })).datasets;
  } catch (e) {
    cache.datasets = null;
    cache.error = `No se pudo obtener la lista de datos: ${e.message}`;
    if (datasetsTries < 3) setTimeout(() => rerender(), 1500);
  } finally {
    datasetsLoading = false;
  }
  rerender();
}

function periodsOf(ds) {
  if (!ds) return [];
  const out = [];
  if (ds.frequency === "anual") {
    for (let y = Number(ds.first); y <= Number(ds.last); y++) out.push(String(y));
  } else {
    let [y, q] = [Number(ds.first.slice(0, 4)), Number(ds.first.slice(-1))];
    const end = ds.last;
    while (true) {
      const p = `${y}Q${q}`;
      out.push(p);
      if (p === end || out.length > 2000) break;
      [y, q] = q === 4 ? [y + 1, 1] : [y, q + 1];
    }
  }
  return out;
}

function datasetLabel(d) {
  return `${d.synthetic ? "[SINTÉTICO] " : ""}${d.meta.titulo || d.id} (${d.first}–${d.last})`;
}

/** Si el conjunto guardado en el estado ya no existe (país borrado, D-31), se pasa al primero
 *  disponible: países guardados primero, datos sintéticos de ejemplo como último recurso. */
function ensureDatasets(store, P, ds) {
  if (!ds.length) return;
  const has = (id) => ds.some((d) => d.id === id);
  const bds = ds.find((d) => d.id === P.b_dataset);
  const perOk = bds && periodsOf(bds).includes(P.b_period);
  if (has(P.dataset) && has(P.b_dataset) && perOk) return;
  queueMicrotask(() => store.update((d) => {
    if (!has(d.potential.dataset)) {
      d.potential.dataset = ds[0].id; d.potential.alpha = ""; d.potential.start = ""; d.potential.end = "";
    }
    if (!has(d.potential.b_dataset)) d.potential.b_dataset = ds[0].id;
    const b = ds.find((x) => x.id === d.potential.b_dataset);
    if (!periodsOf(b).includes(d.potential.b_period)) d.potential.b_period = b.last;
  }));
}

function usePotential(view, value, what) {
  if (!Number.isFinite(value)) return;
  view.store.update((d) => { d.params.Y_P = value; });
  view.toast(`Y^P = ${fmtNum(value, 2)} (${what}) copiado a las secciones 1–4. Los niveles cambian; ` +
    "los resultados en % no.");
}

function buildRequest(state, route) {
  const P = state.potential;
  if (route === "A") {
    return { route: "A", preset: state.presetId, deep: { ...state.deep, labor_mode: state.labor_mode } };
  }
  if (route === "B") {
    const observed = {};
    for (const [k, v] of Object.entries(P.observed || {})) if (v !== "" && v !== null && Number.isFinite(Number(v))) observed[k] = Number(v);
    return { route: "B", preset: state.presetId, params: state.params, mode: P.b_mode,
      dataset: P.b_dataset, period: P.b_period, observed };
  }
  const req = { route: "C", dataset: P.dataset, methods: P.methods, trend_breaks: P.trend_breaks };
  for (const k of ["hp_lambda", "alpha", "start", "end"]) if (P[k] !== "" && P[k] !== null) req[k] = k === "start" || k === "end" ? String(P[k]) : Number(P[k]);
  if (P.kalman_phillips !== "auto") req.kalman_phillips = P.kalman_phillips === "si";
  return req;
}

async function compute(view, route) {
  cache.busy = route;
  cache.error = null;
  view.rerenderAll();
  try {
    cache.results[route] = await post(buildRequest(view.store.get(), route));
  } catch (e) {
    cache.error = e.message;
  }
  cache.busy = null;
  view.rerenderAll();
}

// ------------------------------------------------------------------ controles

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "on") for (const [ev, f] of Object.entries(v)) e.addEventListener(ev, f);
    else if (k in e) e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids);
  return e;
}

function controls(view) {
  const { state, store, controlsEl } = view;
  const P = state.potential;
  loadDatasets(view.rerenderAll);
  const set = (fn) => store.update((d) => { fn(d.potential); }, { soft: true });
  const routeSel = el("select", { on: { change: () => store.update((d) => {
    d.potential.route = routeSel.value;
    const first = { A: "a_sweep", B: "b_bars", C: "c_levels" }[routeSel.value];
    d.panels[view.index].chart = first;
  }) } });
  for (const [v, t] of [["A", "A · Estructural (parámetros profundos)"], ["B", "B · Inversión del modelo (un año)"],
    ["C", "C · Estadística (series históricas)"]]) routeSel.append(new Option(t, v));
  routeSel.value = P.route;
  controlsEl.append(el("label", {}, "Vía: ", routeSel));
  const ds = cache.datasets || [];
  ensureDatasets(store, P, ds);
  // D-31: sin países guardados solo quedan los datos sintéticos de ejemplo
  if (cache.datasets && !ds.some((d) => d.country)) {
    controlsEl.append(el("div", { className: "warnbox no-country" },
      "No hay ningún país cargado: solo están los datos sintéticos de ejemplo. ",
      el("button", { className: "primary", textContent: "Importar un país…",
        on: { click: () => view.ctx.openCountryWizard() } })));
  }

  if (P.route === "C") {
    const dsSel = el("select", { on: { change: () => store.update((d) => {
      d.potential.dataset = dsSel.value; d.potential.alpha = ""; d.potential.start = ""; d.potential.end = "";
    }) } });
    for (const d of ds) dsSel.append(new Option(datasetLabel(d), d.id));
    dsSel.value = P.dataset;
    const meta = ds.find((d) => d.id === P.dataset)?.meta || {};
    const fs = el("fieldset", {}, el("legend", {}, "Métodos"));
    for (const [m, t] of METHODS) {
      const c = el("input", { type: "checkbox", checked: P.methods.includes(m),
        on: { change: () => set((p) => { p.methods = METHODS.map(([x]) => x).filter((x) => (x === m ? c.checked : p.methods.includes(x))); }) } });
      fs.append(el("label", {}, c, ` ${t}`));
    }
    const inp = (key, ph, w = "5rem") => {
      const i = el("input", { type: "text", value: P[key] ?? "", placeholder: ph,
        on: { change: () => set((p) => { p[key] = i.value.trim(); }) } });
      i.style.width = w;
      return i;
    };
    const tb = el("select", { on: { change: () => set((p) => { p.trend_breaks = tb.value; }) } });
    for (const [v, t] of [["none", "sin ruptura"], ["level", "nivel"], ["slope", "pendiente"], ["both", "nivel y pendiente"]]) tb.append(new Option(t, v));
    tb.value = P.trend_breaks;
    const kp = el("select", { on: { change: () => set((p) => { p.kalman_phillips = kp.value; }) } });
    for (const [v, t] of [["auto", `según los datos (${(meta.kalman_phillips || "sí").split(" ")[0]})`], ["si", "con Phillips"], ["no", "sin Phillips"]]) kp.append(new Option(t, v));
    kp.value = P.kalman_phillips;
    controlsEl.append(el("label", {}, "Datos: ", dsSel), fs,
      el("label", {}, "λ (HP) ", inp("hp_lambda", "auto")),
      el("label", {}, "α ", inp("alpha", (meta.alpha_sugerido || "0.3").split(" ")[0], "4.5rem")),
      el("label", {}, "Desde ", inp("start", (meta.inicio_sugerido || "").split(" ")[0] || "inicio")),
      el("label", {}, "hasta ", inp("end", "final")),
      el("label", {}, "Ruptura en tendencias: ", tb),
      el("label", {}, "Kalman: ", kp));
  } else if (P.route === "B") {
    const dsSel = el("select", { on: { change: () => store.update((d) => {
      d.potential.b_dataset = dsSel.value;
      const nd = ds.find((x) => x.id === dsSel.value); d.potential.b_period = nd ? nd.last : "";
    }) } });
    for (const d of ds) dsSel.append(new Option(datasetLabel(d), d.id));
    dsSel.value = P.b_dataset;
    const per = el("select", { on: { change: () => set((p) => { p.b_period = per.value; }) } });
    for (const p of periodsOf(ds.find((d) => d.id === P.b_dataset)).reverse()) per.append(new Option(p, p));
    per.value = P.b_period;
    const mode = el("select", { on: { change: () => set((p) => { p.b_mode = mode.value; }) } });
    for (const [v, t] of [["flexible", "abierta, flexible"], ["fixed", "abierta, tipo fijo"], ["closed", "cerrada"]]) mode.append(new Option(t, v));
    mode.value = P.b_mode;
    const fs = el("fieldset", {}, el("legend", {}, "Valores a mano (fracciones; vacío = de la serie o 0)"));
    for (const k of ["pi_e", "efp", "ss", "ln_tt", "gp", "tp", "r_disc", "pi_ext"]) {
      const i = el("input", { type: "text", value: P.observed?.[k] ?? "", placeholder: k,
        on: { change: () => set((p) => { p.observed = { ...(p.observed || {}), [k]: i.value.trim() }; }) } });
      i.style.width = "4.5rem";
      fs.append(el("label", {}, `${k} `, i));
    }
    controlsEl.append(el("label", {}, "Datos: ", dsSel), el("label", {}, "Periodo: ", per),
      el("label", {}, "Modelo: ", mode), fs,
      el("span", { className: "muted" }, "Usa los parámetros actuales de la barra lateral."));
  } else {
    controlsEl.append(el("span", { className: "muted" },
      "Usa los parámetros profundos de la sección 3 (A_N, A_X, L, α, τ, r̄, δ…) del preset actual."));
  }
  const btn = el("button", { className: "primary", textContent: cache.busy ? "Calculando…" : "Calcular",
    disabled: Boolean(cache.busy), on: { click: () => compute(view, store.get().potential.route) } });
  controlsEl.append(btn);
}

// ------------------------------------------------------------------ gráficos

function message(chartEl, text) {
  window.Plotly.purge(chartEl);
  // con 3–4 paneles el botón «Calcular» está dentro de «⚙ Controles» (plegado)
  const hint = chartEl.closest("#panels.l3, #panels.l4") && text.startsWith("Pulsa")
    ? " Con 3 o 4 paneles, ábrelo en «⚙ Controles», arriba." : "";
  chartEl.innerHTML = `<p class="spinner">${escapeHtml(text + hint)}</p>`;
}

function breakShapes(res) {
  // franjas suaves donde los filtros pueden sesgarse (D-14, D-23)
  const shapes = [];
  const t = res.periods, f = res.break_flags;
  let a = null;
  for (let i = 0; i <= t.length; i++) {
    if (i < t.length && f[i]) { if (a === null) a = i; } else if (a !== null) {
      // eje de categorías: se usan índices (una cadena como "2012" se tomaría como índice 2012)
      shapes.push({ type: "rect", xref: "x", yref: "paper", x0: a - 0.5, x1: i - 0.5, y0: 0, y1: 1,
        fillcolor: "rgba(242,166,0,.12)", line: { width: 0 }, layer: "below" });
      a = null;
    }
  }
  return shapes;
}

// D-34: periodos proyectados (Y_proyeccion = 1, p. ej. WEO), sombreados en gris con un rótulo;
// no son datos observados y la tabla usa el último periodo observado
function projShapes(res) {
  const f = res.projected || [];
  const i0 = f.indexOf(true);
  if (i0 < 0) return { shapes: [], annotations: [] };
  return {
    shapes: [{ type: "rect", xref: "x", yref: "paper", x0: i0 - 0.5, x1: f.length - 0.5, y0: 0, y1: 1,
      fillcolor: "rgba(120,120,120,.13)", line: { width: 0 }, layer: "below" }],
    annotations: [{ xref: "x", yref: "paper", x: (i0 - 0.5 + f.length - 0.5) / 2, y: 0.99, yanchor: "top",
      text: "Proyección (no observado)", showarrow: false, font: { size: 10, color: "#666" } }],
  };
}
// marca «(proyección)» en el texto emergente de cada punto proyectado
const projHover = (res) => (res.projected || []).map((p) => (p ? " (proyección)" : ""));

function chartC(view, kind) {
  const { chartEl, state } = view;
  const res = cache.results.C;
  if (!res) return message(chartEl, cache.busy ? "Calculando…" : "Pulsa «Calcular» para estimar el PIB potencial.");
  view.setBanner(res.dataset.synthetic ? "DATOS SINTÉTICOS — no son datos reales de ningún país" : null);
  view.setNotices(res.notices.map((n) => ({ ...n, where: n.method ? [n.method] : [] })));
  const x = res.periods;
  const ms = Object.entries(res.methods).filter(([, r]) => !r.error);
  const errs = Object.entries(res.methods).filter(([, r]) => r.error);
  if (kind === "c_table") {
    window.Plotly.purge(chartEl);
    const acc = res.accuracy || {};
    // columnas mínimas para que quepa en 3–4 paneles: el periodo va a la cabecera si es común, y la
    // columna «Y^P anual» solo aparece con datos no anuales (en los anuales coincide con Y^P)
    const periods = [...new Set(ms.map(([, r]) => r.last_period))];
    const commonPer = periods.length === 1 ? periods[0] : null;
    const annualCol = (res.per_year || 1) !== 1;
    const rows = ms.map(([m, r]) => `<tr><td class="wrap"><button class="small use-yp" data-m="${m}" title="Usar el Y^P anual de ${escapeHtml(r.label)} (${fmtNum(r.to_params.Y_P, 1)}) en las secciones 1–4">Usar</button>
      <span class="swatch-inline" style="border-top-color:${METHOD_COLORS[m]}"></span>${escapeHtml(r.label)}</td>
      ${commonPer ? "" : `<td>${escapeHtml(r.last_period)}</td>`}<td>${fmtNum(r.Y_P_last, 1)}</td><td>${fmtNum(r.gap_last * 100, 2)} %</td>
      ${annualCol ? `<td>${fmtNum(r.to_params.Y_P, 1)}</td>` : ""}
      ${res.accuracy ? `<td>${fmtNum(acc[m]?.corr_gap, 3)}</td><td>${fmtNum((acc[m]?.rmse_gap ?? NaN) * 100, 2)}</td>` : ""}</tr>`).join("");
    chartEl.innerHTML = `<div class="table-scroll"><table class="data compact"><thead><tr><th title="«Usar» copia el Y^P anual a los modelos">Método</th>${commonPer ? "" : "<th>Periodo</th>"}<th>Y^P${commonPer ? ` ${escapeHtml(commonPer)}` : ""}</th><th>Gap</th>
      ${annualCol ? "<th title=\"Y^P anualizado, que es el que usan los modelos (D-21)\">Y^P anual¹</th>" : ""}${res.accuracy ? "<th title=\"Correlación con el gap verdadero (solo datos sintéticos)\">Corr.²</th><th title=\"Raíz del error cuadrático medio del gap, en puntos porcentuales\">RMSE²</th>" : ""}</tr></thead>
      <tbody>${rows}${errs.map(([, r]) => `<tr><td>${escapeHtml(r.label)}</td><td colspan="6" class="muted wrap">${escapeHtml(r.error)}</td></tr>`).join("")}</tbody></table></div>
      <p class="muted" style="margin:.2rem .6rem;font-size:.78rem">«Usar» copia a las secciones 1–4 el Y^P anual${annualCol ? " (¹ Y^P anualizado, D-21)" : ""}.${res.accuracy ? " ² Frente al gap verdadero de los datos sintéticos (correlación; RMSE en p.p.)." : ""}</p>
      ${projNote(res, ms)}
      <p class="muted" style="margin:.2rem .6rem;font-size:.78rem">Datos: ${escapeHtml(res.dataset.meta.titulo || res.dataset.id)}. Fuente: ${escapeHtml(res.dataset.meta.fuente || "—")}. Descarga: ${escapeHtml(res.dataset.meta.fecha_descarga || "—")}. Unidades: ${escapeHtml(res.dataset.meta.unidades || "—")}.</p>`;
    chartEl.querySelectorAll("button[data-m]").forEach((b) => b.addEventListener("click", () =>
      usePotential(view, res.methods[b.dataset.m].to_params.Y_P, res.methods[b.dataset.m].label)));
    return;
  }
  if (chartEl.querySelector("table, p")) chartEl.innerHTML = "";
  if (kind === "c_lambda") {
    const s = res.hp_sensitivity;
    const ph = projHover(res), pj = projShapes(res);
    const traces = s.lambda.map((lam, k) => ({ x, y: s.gap[k].map((g) => g * 100), mode: "lines", customdata: ph,
      name: `λ = ${fmtNum(lam, lam < 10 ? 2 : 0)}`, line: { width: 2, color: ["#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2"][k % 5] },
      hovertemplate: `λ = ${lam}<br>%{x}%{customdata}: %{y:.2f} %<extra></extra>` }));
    return draw(chartEl, traces, baseLayout({
      title: { text: "Sensibilidad del gap del filtro HP a λ", font: { size: 14 }, x: 0.01 },
      yaxis: { ...AXIS, title: { ...AXIS.title, text: "Gap (% del potencial)" }, ticksuffix: " %" },
      xaxis: { ...AXIS, type: "category", nticks: 12 }, shapes: [...breakShapes(res), ...pj.shapes], annotations: pj.annotations,
    }));
  }
  const traces = [];
  const ph = projHover(res), pj = projShapes(res);
  if (kind === "c_levels") {
    traces.push({ x, y: res.Y, mode: "lines", name: pj.shapes.length ? "PIB observado y proyectado" : "PIB observado",
      line: { color: "#191919", width: 2 }, customdata: ph,
      hovertemplate: "%{x}%{customdata}: %{y:,.1f}<extra>PIB</extra>" });
  }
  if (res.truth) {
    traces.push({ x, y: kind === "c_levels" ? res.truth.Y_P : res.truth.gap.map((g) => g * 100), mode: "lines",
      name: "Verdad sintética", line: { color: "#9aa0a6", width: 3, dash: "dot" },
      hovertemplate: "%{x}: %{y:,.2f}<extra>verdad sintética</extra>" });
  }
  for (const [m, r] of ms) {
    traces.push({ x, y: kind === "c_levels" ? r.Y_P : r.gap.map((g) => (g === null ? null : g * 100)), mode: "lines",
      name: r.label, line: { color: METHOD_COLORS[m], dash: METHOD_DASH[m], width: 2 }, customdata: ph,
      hovertemplate: `%{x}%{customdata}: %{y:,.2f}<extra>${escapeHtml(r.label)}</extra>` });
    if (kind === "c_gap" && m === "kalman" && r.gap_lo) {
      traces.push({ x: [...x, ...[...x].reverse()], y: [...r.gap_hi.map((g) => g * 100), ...[...r.gap_lo].reverse().map((g) => g * 100)],
        fill: "toself", fillcolor: "rgba(106,76,226,.12)", line: { width: 0 }, hoverinfo: "skip",
        name: "Kalman: banda del 95 %" });
    }
  }
  draw(chartEl, traces, baseLayout({
    title: { text: kind === "c_levels" ? "PIB observado y potencial por método" : "Brecha de producto por método",
      font: { size: 14 }, x: 0.01 },
    xaxis: { ...AXIS, type: "category", nticks: 12 },
    yaxis: kind === "c_levels"
      ? { ...AXIS, title: { ...AXIS.title, text: res.dataset.meta.unidades ? "PIB real (ver unidades en la tabla)" : "PIB real" } }
      : { ...AXIS, title: { ...AXIS.title, text: "Gap = Y/Y^P − 1 (%)" }, ticksuffix: " %", range: gapRange(ms) },
    shapes: [...breakShapes(res), ...pj.shapes], annotations: pj.annotations, hovermode: "x unified",
  }));
}

// D-34: nota de la tabla cuando la serie trae proyecciones
function projNote(res, ms) {
  const f = res.projected || [];
  const i0 = f.indexOf(true);
  if (i0 < 0) return "";
  const proj = ms.filter(([, r]) => r.Y_P_proj_last != null)
    .map(([, r]) => `${escapeHtml(r.label)} ${fmtNum(r.Y_P_proj_last, 1)}`).join("; ");
  return `<p class="muted warnbox" style="margin:.2rem .6rem;font-size:.78rem">${escapeHtml(res.periods[i0])}–${escapeHtml(res.periods[f.length - 1])}: proyecciones, no datos observados (D-34). La tabla y «Usar» toman el último periodo observado (${escapeHtml(res.last_observed)}).${proj ? ` Y^P al final de la proyección (${escapeHtml(res.periods[f.length - 1])}), solo informativo: ${proj}.` : ""}</p>`;
}

// Rango del eje del gap según las estimaciones puntuales: la banda del Kalman puede ser muy
// ancha (ciclo persistente, D-26) y no debe aplastar las demás series; se recorta.
function gapRange(ms) {
  const v = ms.flatMap(([, r]) => r.gap || []).filter((g) => g !== null && Number.isFinite(g)).map((g) => g * 100);
  if (!v.length) return undefined;
  const lo = Math.min(...v), hi = Math.max(...v), pad = Math.max(0.5, 0.15 * (hi - lo));
  return [lo - pad, hi + pad];
}

function chartB(view) {
  const { chartEl } = view;
  const res = cache.results.B;
  if (!res) return message(chartEl, cache.busy ? "Calculando…" : "Pulsa «Calcular» para invertir el modelo.");
  view.setBanner(res.source?.synthetic ? "DATOS SINTÉTICOS — no son datos reales de ningún país" : null);
  view.setNotices([...res.notices.map((n) => ({ ...n, where: [] })),
    ...Object.entries(res.notes).map(([k, t]) => ({ code: k, severity: "info", message: t, where: [] }))]);
  if (chartEl.querySelector("p")) chartEl.innerHTML = "";
  const est = Object.entries(res.estimates).filter(([, e]) => e);
  const colors = { phillips: "#257de0", taylor: "#f47230", is: "#00b894" };
  draw(chartEl, [{
    type: "bar", x: est.map(([, e]) => e.label), y: est.map(([, e]) => e.gap * 100),
    marker: { color: est.map(([k]) => colors[k]), line: { color: "#fff", width: 2 } },
    text: est.map(([, e]) => `${fmtNum(e.gap * 100, 2)} %<br>Y^P ${fmtNum(e.Y_P, 1)}`), textposition: "outside",
    hovertemplate: "%{x}<br>gap %{y:.2f} %<extra></extra>", cliponaxis: false,
  }], baseLayout({
    title: { text: `Gap implícito por ecuación — ${escapeHtml(String(res.source?.id ? `${res.source.id}, ${res.observed ? "" : ""}` : "valores a mano"))} (mediana ${fmtNum(res.summary.gap_median * 100, 2)} %)`, font: { size: 14 }, x: 0.01 },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "Gap (% de Y^P)" }, ticksuffix: " %", zeroline: true },
    xaxis: { ...AXIS }, showlegend: false, bargap: 0.45,
  }));
  view.setFoot(`<button class="primary small" id="useB">Usar Y^P = ${fmtNum(res.to_params.Y_P, 1)} (mediana, nivel anual) en los modelos</button>
    <span class="muted"> Dispersión: ${fmtNum(res.summary.gap_range * 100, 2)} p.p. · π = ${fmtNum(res.observed.pi * 100, 2)} %, πᵉ = ${fmtNum(res.observed.pi_e * 100, 2)} %, i${res.i_series && res.i_series.series !== "lending" ? ` (${escapeHtml(res.i_series.label)}, D-32)` : ""} = ${fmtNum(res.observed.i * 100, 2)} %</span>`,
  (foot) => foot.querySelector("#useB").addEventListener("click", () => usePotential(view, res.to_params.Y_P, "vía B, mediana")));
}

function chartA(view) {
  const { chartEl, state } = view;
  const res = cache.results.A;
  if (!res) return message(chartEl, cache.busy ? "Calculando…" : "Pulsa «Calcular» para obtener Y^P estructural.");
  view.setBanner(null);
  view.setNotices(res.notices.map((n) => ({ ...n, where: [] })));
  if (chartEl.querySelector("p")) chartEl.innerHTML = "";
  const names = Object.keys(res.sweeps);
  const name = names.includes(state.potential.a_param) ? state.potential.a_param : names[0];
  const sw = res.sweeps[name];
  draw(chartEl, [
    { x: sw.values, y: sw.Y, mode: "lines", line: { color: "#257de0", width: 2 }, name: "Y^P",
      hovertemplate: `${name} = %{x:.4g}<br>Y^P = %{y:,.4g}<extra></extra>` },
    { x: [sw.base], y: [res.Y_P], mode: "markers", marker: { size: 10, color: "#191919", line: { color: "#fff", width: 2 } },
      name: "actual", hovertemplate: "actual<extra></extra>" },
  ], baseLayout({
    title: { text: `Vía A: Y^P = ${fmtNum(res.Y_P, 2)} · elasticidad respecto de ${name}: ${fmtNum(res.elasticities[name], 3)}`, font: { size: 14 }, x: 0.01 },
    xaxis: { ...AXIS, title: { ...AXIS.title, text: name } },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Y^P (${state.units.currency})` } }, showlegend: false,
  }));
  const opts = names.map((n) => `<option value="${n}"${n === name ? " selected" : ""}>${n}</option>`).join("");
  view.setFoot(`<label>Parámetro: <select id="aPar">${opts}</select></label>
    <button class="primary small" id="useA">Usar este Y^P en los modelos</button>`, (foot) => {
    foot.querySelector("#aPar").addEventListener("change", (e) => view.store.update((d) => { d.potential.a_param = e.target.value; }, { soft: true }));
    foot.querySelector("#useA").addEventListener("click", () => usePotential(view, res.Y_P, "vía A"));
  });
}

export const potentialSection = {
  id: "potential", label: "5 · PIB potencial",
  charts: [["c_levels", "C · PIB observado y potencial"], ["c_gap", "C · Gap por método"],
    ["c_lambda", "C · Sensibilidad a λ (HP)"], ["c_table", "C · Tabla y «Usar este Y^P»"],
    ["b_bars", "B · Gap por Phillips, Taylor e IS"], ["a_sweep", "A · Y^P frente a un parámetro"]],
  controls,
  draw(view) {
    view.setFoot("");
    if (cache.error) view.setNotices([{ code: "api", severity: "error", message: cache.error, where: [] }]);
    else view.setNotices([]);
    const c = view.panel.chart;
    if (c.startsWith("c_")) chartC(view, c);
    else if (c === "b_bars") chartB(view);
    else chartA(view);
    if (cache.error) view.setNotices([{ code: "api", severity: "error", message: cache.error, where: [] }]);
  },
};
