// Sección 3 (estado estacionario, ec. 36–52) y sección 4 (dinámica, A1–A6).
import { makeParams } from "../../engine/params.js";
import { shockProfile, simulate } from "../../engine/dynamic.js";
import { isRrCurves } from "../../engine/analysis.js";
import { withParams } from "../../engine/params.js";
import { longRunClosed, longRunOpen } from "../../engine/steady_state.js";
import { escapeHtml, fmtNum, rateConv } from "../format.js";
import { AXIS, baseLayout, draw, gapGrid } from "../plot.js";
import { DEEP_CLOSED, DEEP_OPEN } from "../store.js";

// ------------------------------------------------------------------ sección 3

const DEEP_LABEL = {
  A_N: "PTF no transables A_N", A_X: "PTF exportables A_X", P_X: "Precio de exportación P_X",
  L: "Empleo total L", alpha: "Participación del capital α", tau: "Impuesto τ",
  r_bar: "Tasa real de equilibrio r̄", delta: "Depreciación δ", c_lr: "Consumo / Y (largo plazo)",
  L_N: "Empleo no transables L_N (solo si es exógeno)", A: "PTF A", rho_time: "Preferencia temporal ρ",
};

const LR_OUT_OPEN = [["Y", "Y^SS (= Y^P)"], ["K", "Capital K^SS"], ["K_Y", "K / Y"], ["psi", "ψ = δK/Y (inversión / Y)"],
  ["c_lr", "c (consumo / Y)"], ["x", "x (exportaciones / Y)"], ["im", "im (importaciones / Y)"], ["nx", "nx (exportaciones netas / Y)"],
  ["omega", "ω = L_N / L"], ["wage_ratio", "Salario X / salario N"]];
const LR_OUT_CLOSED = [["Y", "Y^SS (= Y^P)"], ["K", "Capital K^SS"], ["K_Y", "K / Y"], ["psi", "ψ = δK/Y (inversión / Y)"],
  ["c_lr", "c (consumo / Y)"]];
const LEVEL_OUT = ["Y", "K"];

function isClosedPreset(ctx, state) {
  return ctx.presets[state.presetId].mode === "closed";
}

function solveLongRun(state, closed, deep = state.deep) {
  if (closed) return longRunClosed(deep);
  return longRunOpen({ ...deep, L_N: deep.L_N ?? null, labor_mode: state.labor_mode });
}

/** Composición del PIB de largo plazo: c + ψ + γ + x − im = 1 (ec. 52, D-12). */
function drawComposition(el, lr, closed) {
  const parts = [["c (consumo)", lr.c_lr, "#257de0"], ["ψ (inversión)", lr.psi, "#f47230"], ["γ (gasto público)", lr.gamma, "#00b894"]];
  if (!closed) parts.push(["x (exportaciones)", lr.x, "#f2a600"], ["−im (importaciones)", -lr.im, "#ee7fac"]);
  const total = parts.reduce((a, [, v]) => a + v, 0);
  draw(el, [
    { type: "bar", x: parts.map(([l]) => l), y: parts.map(([, v]) => v * 100),
      marker: { color: parts.map(([, , c]) => c), line: { color: "#ffffff", width: 1 } },
      text: parts.map(([, v]) => `${fmtNum(v * 100, 1)} %`), textposition: "outside", cliponaxis: false,
      hovertemplate: "%{x}: %{y:.2f} % de Y<extra></extra>" },
  ], baseLayout({
    title: { text: `Composición del PIB de largo plazo (suma = ${fmtNum(total * 100, 2)} %; ec. 52, D-12)`, font: { size: 14 }, x: 0.01 },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "% de Y^SS" }, zeroline: true },
    barcornerradius: 4, showlegend: false,
  }));
}

export const steadySection = {
  id: "steady", label: "3 · Estado estacionario",
  charts: [["sweep", "Variable de largo plazo frente a un parámetro profundo"],
    ["composition", "Composición del PIB de largo plazo"], ["table", "Ratios de largo plazo"]],
  controls(view) {
    const { state, store, ctx, controlsEl } = view;
    const closed = isClosedPreset(ctx, state);
    const names = closed ? DEEP_CLOSED : DEEP_OPEN.filter((n) => n !== "L_N" || state.labor_mode === "exogenous");
    const fs = document.createElement("fieldset");
    fs.innerHTML = `<legend>Parámetros profundos (${closed ? "economía cerrada, ec. 36–42" : "economía abierta, ec. 43–52"})</legend>`;
    for (const n of names) {
      const lab = document.createElement("label");
      const inp = document.createElement("input");
      inp.type = "number"; inp.step = "any"; inp.value = state.deep[n] ?? "";
      inp.title = DEEP_LABEL[n] || n;
      inp.addEventListener("change", () => {
        const v = Number(inp.value);
        if (Number.isFinite(v)) store.update((d) => { d.deep[n] = v; }, { soft: true });
      });
      lab.append(`${n} `, inp);
      lab.title = DEEP_LABEL[n] || n;
      fs.append(lab);
    }
    if (!closed) {
      const sel = document.createElement("select");
      sel.innerHTML = `<option value="wage_equalization">L_N por igualación salarial (ec. 47, D-17)</option>
        <option value="exogenous">L_N exógeno (como en las hojas)</option>`;
      sel.value = state.labor_mode;
      sel.addEventListener("change", () => store.update((d) => { d.labor_mode = sel.value; }));
      fs.append(sel);
    }
    const ps = document.createElement("select");
    for (const n of names) ps.append(new Option(DEEP_LABEL[n] || n, n));
    ps.value = names.includes(state.steady.param) ? state.steady.param : names[0];
    ps.addEventListener("change", () => store.update((d) => { d.steady.param = ps.value; }, { soft: true }));
    const lab = document.createElement("label");
    lab.append("Barrer: ", ps);
    const outs = closed ? LR_OUT_CLOSED : LR_OUT_OPEN;
    const os = document.createElement("select");
    for (const [k, t] of outs) os.append(new Option(t, k));
    os.value = outs.some(([k]) => k === state.steady.out) ? state.steady.out : "Y";
    os.addEventListener("change", () => store.update((d) => { d.steady.out = os.value; }, { soft: true }));
    const lab2 = document.createElement("label");
    lab2.append("Medir: ", os);
    const btn = document.createElement("button");
    btn.className = "primary";
    btn.textContent = "Usar este Y^P (y los ratios) en los modelos";
    btn.addEventListener("click", () => {
      const lr = solveLongRun(store.get(), closed);
      store.update((d) => { Object.assign(d.params, lr.to_params); });
      view.toast(`Y^P = ${fmtNum(lr.Y, 3)} y ratios de largo plazo copiados a las secciones 1–4. ` +
        "Los niveles cambian; los resultados en % no.");
    });
    controlsEl.append(fs, lab, lab2, btn);
  },
  draw(view) {
    const { state, ctx, panel, chartEl, setNotices } = view;
    const closed = isClosedPreset(ctx, state);
    let lr;
    try { lr = solveLongRun(state, closed); } catch (e) {
      setNotices([{ code: "error", severity: "error", message: e.message, where: [] }]); return;
    }
    setNotices(lr.notices.map((n) => ({ ...n, where: [] })));
    if (panel.chart === "table") {
      window.Plotly.purge(chartEl);
      const rows = [["Y^SS (= Y^P)", lr.Y, 3], ["K^SS", lr.K, 3], ["K/Y", lr.K_Y, 3], ["ψ = δK/Y", lr.psi, 4],
        ["c (consumo / Y)", lr.c_lr, 4], ["γ = τ", lr.gamma, 4]];
      if (!closed) rows.push(["x (exportaciones / Y)", lr.x, 4], ["im (importaciones / Y)", lr.im, 4],
        ["nx = 1 − c − ψ − γ", lr.nx, 4], ["ω = L_N / L", lr.omega, 4], ["Salario X / salario N", lr.wage_ratio, 4]);
      rows.push(["PMgK neto (= r̄)", lr.mpk_net, 4]);
      chartEl.innerHTML = `<table class="data"><thead><tr><th>Largo plazo (${closed ? "ec. 36–42" : "ec. 43–52"})</th><th>Valor</th></tr></thead><tbody>${
        rows.map(([a, v, d]) => `<tr><td>${a}</td><td>${fmtNum(v, d)}</td></tr>`).join("")}</tbody></table>`;
      return;
    }
    if (chartEl.querySelector("table")) chartEl.innerHTML = "";
    if (panel.chart === "composition") { drawComposition(chartEl, lr, closed); return; }
    const names = closed ? DEEP_CLOSED : DEEP_OPEN;
    const name = names.includes(state.steady.param) ? state.steady.param : names[0];
    const outs = closed ? LR_OUT_CLOSED : LR_OUT_OPEN;
    const [out, outLab] = outs.find(([k]) => k === state.steady.out) || outs[0];
    const isLevel = LEVEL_OUT.includes(out) || out === "K_Y" || out === "wage_ratio";
    const fy = isLevel ? (v) => v : (v) => v * 100;
    const unit = LEVEL_OUT.includes(out) ? state.units.currency : isLevel ? "cociente" : "% de Y";
    const v0 = state.deep[name];
    const xs = Array.from({ length: 41 }, (_, i) => v0 * (0.5 + i / 40));
    const ys = xs.map((x) => {
      try { const v = solveLongRun(state, closed, { ...state.deep, [name]: x })[out]; return Number.isFinite(v) ? fy(v) : null; } catch { return null; }
    });
    draw(chartEl, [
      { x: xs, y: ys, mode: "lines", line: { color: "#257de0", width: 2 }, name: outLab,
        hovertemplate: `${escapeHtml(name)} = %{x:.4g}<br>${escapeHtml(outLab)} = %{y:.4g}<extra></extra>` },
      { x: [v0], y: [fy(lr[out])], mode: "markers", marker: { size: 10, color: "#191919", line: { color: "#fff", width: 2 } },
        name: "valor actual", hovertemplate: `actual: %{x:.4g} → %{y:.4g}<extra></extra>` },
    ], baseLayout({
      title: { text: `${outLab} frente a ${DEEP_LABEL[name] || name} (${closed ? "ec. 36–42" : "ec. 43–52"})`, font: { size: 14 }, x: 0.01 },
      xaxis: { ...AXIS, title: { ...AXIS.title, text: DEEP_LABEL[name] || name } },
      yaxis: { ...AXIS, title: { ...AXIS.title, text: `${outLab} (${unit})` } },
      showlegend: false,
    }));
  },
};

// ------------------------------------------------------------------ sección 4

const DYN_VARS = [["gap", "Brecha de producto"], ["pi", "Inflación π"], ["r", "Tasa real r"],
  ["i", "Tasa nominal i"], ["q", "Tipo de cambio real q"], ["nx_ratio", "Exportaciones netas / Y^P"]];
const DYN_SHOCKS = ["ln_tt", "efp", "r_disc", "gp", "tp", "ss", "pie_gap", "dd_c", "dd_i"];
const KINDS = [["impulse", "Impulso (un periodo)"], ["temporary", "Temporal"], ["permanent", "Permanente"],
  ["ar1", "Persistente (AR(1))"]];

export const dynamicSection = {
  id: "dynamic", label: "4 · Dinámica",
  charts: [["paths", "Trayectorias tras un shock"], ["isrr_t", "IS/RR por periodo"],
    ["sensitivity", "Efecto de ρ y φ_Icyc"]],
  controls(view) {
    const { state, store, ctx, controlsEl } = view;
    const d0 = state.dynamic;
    const fs = document.createElement("fieldset");
    fs.innerHTML = "<legend>Perfil del shock (modo flexible, modelo ampliado; ρ y φ_Icyc en la barra lateral)</legend>";
    const mk = (labelTxt, el) => { const l = document.createElement("label"); l.append(labelTxt, " ", el); fs.append(l); return el; };
    const shock = mk("Shock", document.createElement("select"));
    for (const n of DYN_SHOCKS) shock.append(new Option(ctx.symbols.shocks[n]?.label || n, n));
    shock.value = d0.shock;
    const kind = mk("Perfil", document.createElement("select"));
    for (const [v, t] of KINDS) kind.append(new Option(t, v));
    kind.value = d0.kind;
    const num = (labelTxt, key, scale = 1, step = "any") => {
      const i = document.createElement("input");
      i.type = "number"; i.step = step; i.value = +(d0[key] * scale).toPrecision(8);
      i.addEventListener("change", () => {
        const v = Number(i.value) / scale;
        if (Number.isFinite(v)) store.update((d) => { d.dynamic[key] = v; }, { soft: true });
      });
      return mk(labelTxt, i);
    };
    num("Tamaño (%)", "size", 100);
    num("Inicio", "start", 1, "1");
    num("Persistencia", "persistence");
    num("Duración", "duration", 1, "1");
    num("Periodos T", "T", 1, "1");
    shock.addEventListener("change", () => store.update((d) => { d.dynamic.shock = shock.value; }, { soft: true }));
    kind.addEventListener("change", () => store.update((d) => { d.dynamic.kind = kind.value; }, { soft: true }));
    const vs = document.createElement("fieldset");
    vs.innerHTML = "<legend>Variables</legend>";
    for (const [v, t] of DYN_VARS) {
      const l = document.createElement("label");
      const c = document.createElement("input");
      c.type = "checkbox"; c.checked = d0.vars.includes(v);
      c.addEventListener("change", () => store.update((d) => {
        d.dynamic.vars = DYN_VARS.map(([x]) => x).filter((x) => (x === v ? c.checked : d.dynamic.vars.includes(x)));
      }, { soft: true }));
      l.append(c, " ", t);
      vs.append(l);
    }
    controlsEl.append(fs, vs);
  },
  draw(view) {
    const { state, chartEl, units, setNotices, panel } = view;
    const d = state.dynamic;
    const T = Math.max(4, Math.min(200, Math.round(d.T)));
    let sim, p, path;
    try {
      p = makeParams(state.params);
      path = shockProfile(d.kind, d.size, T, { start: Math.round(d.start), persistence: d.persistence,
        duration: Math.round(d.duration) });
      sim = simulate(p, { [d.shock]: path }, T, "flexible");
    } catch (e) {
      setNotices([{ code: "error", severity: "error", message: e.message, where: [] }]);
      window.Plotly.purge(chartEl); return;
    }
    setNotices(sim.notices.map((n) => ({ ...n, where: [`periodos ${n.periods.join(", ")}`] })));
    if (panel.chart === "isrr_t") { chartEl.classList.remove("tall"); chartEl.style.height = ""; drawIsRrPath(chartEl, p, sim, path, d, units); return; }
    if (panel.chart === "sensitivity") {
      // dos filas necesitan ≈560 px; si falta alto y sobra ancho, los dos gráficos van uno al lado del otro
      const box = chartEl.parentElement;
      const side = box.clientHeight < 560 && box.clientWidth >= 520;
      const hs = side ? box.clientHeight : Math.max(560, box.clientHeight);
      chartEl.classList.toggle("tall", !side);
      chartEl.style.height = side ? "" : `${hs}px`;
      drawSensitivity(chartEl, p, path, d, T, units, side); return;
    }
    const rc = rateConv(units);
    const vars = DYN_VARS.filter(([v]) => d.vars.includes(v));
    if (!vars.length) { window.Plotly.purge(chartEl); return; }
    const t = Array.from({ length: T }, (_, i) => i);
    const traces = [];
    // cada mini-gráfico necesita ≈150 px de alto. Si el panel es más bajo y hay ancho, van en 2 columnas;
    // si aun así no caben, el gráfico se desplaza dentro del panel
    const box = chartEl.parentElement;
    const cols = vars.length > 1 && 150 * vars.length + 60 > box.clientHeight && box.clientWidth >= 520 ? 2 : 1;
    const rows = Math.ceil(vars.length / cols);
    const need = (cols === 2 ? 130 : 150) * rows + 76;   // en 2 columnas cada fila se conforma con algo menos
    const fits = need <= box.clientHeight;
    chartEl.classList.toggle("tall", !fits);
    chartEl.style.height = fits ? "" : `${need}px`;
    const layout = baseLayout({
      title: { text: `Respuesta a un shock de ${d.shock} (${d.kind}) — ${T} periodos`, font: { size: 14 }, x: 0.01 },
      grid: { rows, columns: cols, pattern: "independent", roworder: "top to bottom", ygap: 0.32 + 0.04 * (cols - 1), xgap: 0.14 },
      annotations: [],
      showlegend: false, margin: { l: 56, r: 20, t: 62, b: 44 },   // hueco entre el título y los mini-títulos
    });
    vars.forEach(([v, label], k) => {
      const ax = k === 0 ? "" : String(k + 1);
      const isRate = ["pi", "r", "i"].includes(v);
      const f = isRate ? rc.f : (x) => x * 100;
      const suf = isRate ? rc.suffix : " %";
      traces.push({ x: t, y: (sim.series[v] || []).map(f), xaxis: `x${ax}`, yaxis: `y${ax}`, mode: "lines+markers",
        line: { color: "#257de0", width: 2 }, marker: { size: 8, line: { color: "#ffffff", width: 1.5 } },
        hovertemplate: `t = %{x}<br>${label}: %{y:.3f}${suf}<extra></extra>` });
      const bottom = k + cols >= vars.length;      // último mini-gráfico de su columna
      layout[`xaxis${ax}`] = { ...AXIS, title: bottom ? { ...AXIS.title, text: "Periodo" } : undefined };
      layout[`yaxis${ax}`] = { ...AXIS };
      // título de cada mini-gráfico encima de él (un eje por gráfico; sin títulos verticales que se solapen)
      layout.annotations.push({ xref: `x${ax} domain`, yref: `y${ax} domain`, x: 0, y: 1.04, xanchor: "left",
        yanchor: "bottom", showarrow: false, font: { size: 12 }, text: `${label} (${isRate ? rc.axis : "% de Y^P"})` });
    });
    draw(chartEl, traces, layout);
  },
};

/** IS/RR en el periodo previo al shock, en el del impacto y en el último, con la senda de equilibrios. */
function drawIsRrPath(el, p, sim, path, d, units) {
  const rc = rateConv(units);
  const T = sim.T;
  const start = Math.min(T - 1, Math.max(0, Math.round(d.start)));
  const picks = [...new Set([0, start, T - 1])];
  const COLORS = ["#191919", "#257de0", "#f47230"];
  const DASH = ["solid", "dot", "dash"];
  const fake = picks.map((t) => ({ res: sim.periods[t] }));
  const grid = gapGrid(fake);
  const traces = [];
  picks.forEach((t, j) => {
    const res = sim.periods[t];
    const c = isRrCurves(p, { [d.shock]: path[t] }, "flexible", grid, res.i_prev);
    const name = t === 0 ? "t = 0 (antes del shock)" : t === start ? `t = ${t} (impacto)` : `t = ${t} (final)`;
    const line = { color: COLORS[j], width: 2, dash: DASH[j] };
    traces.push({ x: grid.map((g) => g * 100), y: c.IS.map(rc.f), mode: "lines", line, name, legendgroup: name,
      hovertemplate: `IS · ${name}<br>gap %{x:.2f} %<br>r %{y:.2f}${rc.suffix}<extra></extra>` });
    traces.push({ x: grid.map((g) => g * 100), y: c.RR.map(rc.f), mode: "lines", line: { ...line, width: 1.5 }, name,
      legendgroup: name, showlegend: false, hovertemplate: `RR · ${name}<br>gap %{x:.2f} %<br>r %{y:.2f}${rc.suffix}<extra></extra>` });
  });
  traces.push({ x: sim.series.gap.map((g) => g * 100), y: sim.series.r.map(rc.f), mode: "lines+markers",
    name: "Senda de equilibrios", line: { color: "#7a828c", width: 1.5 },
    marker: { size: 8, color: "#7a828c", line: { color: "#ffffff", width: 1.5 } },
    text: sim.series.gap.map((_, t) => `t = ${t}`),
    hovertemplate: "%{text}<br>gap %{x:.3f} %<br>r %{y:.3f}" + rc.suffix + "<extra></extra>" });
  draw(el, traces, baseLayout({
    title: { text: `IS/RR por periodo tras un shock de ${d.shock}`, font: { size: 14 }, x: 0.01 },
    xaxis: { ...AXIS, title: { ...AXIS.title, text: "Brecha de producto, gap (% de Y^P)" }, ticksuffix: " %" },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: `Tasa de interés real, r (${rc.axis})` } },
  }));
}

/** Misma simulación con varios valores de ρ (suavizado) y de φ_Icyc (acelerador). */
function drawSensitivity(el, p, path, d, T, units, side = false) {
  const rc = rateConv(units);
  const v = d.vars[0] || "gap";
  const label = (DYN_VARS.find(([k]) => k === v) || [v, v])[1];
  const isRate = ["pi", "r", "i"].includes(v);
  const f = isRate ? rc.f : (x) => x * 100;
  const unit = isRate ? rc.axis : "% de Y^P";
  const t = Array.from({ length: T }, (_, i) => i);
  const COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"];
  const DASH = ["solid", "dot", "dash", "dashdot"];
  const sets = [["rho_smooth", "ρ", [0, 0.3, 0.6, 0.9]], ["phi_Icyc", "φ_Icyc", [0, 0.2, 0.4, 0.6]]];
  const traces = [];
  const ann = [];
  sets.forEach(([param, sym, vals], j) => {
    const ax = j === 0 ? "" : "2";
    vals.forEach((val, k) => {
      let sim;
      try { sim = simulate(withParams(p, { [param]: val }), { [d.shock]: path }, T, "flexible"); } catch { return; }
      const bad = sim.notices.some((n) => n.code === "dynamic_unstable");
      const cur = Math.abs((p[param] ?? 0) - val) < 1e-12 ? " (actual)" : "";
      traces.push({ x: t, y: (sim.series[v] || []).map(f), xaxis: `x${ax}`, yaxis: `y${ax}`, mode: "lines",
        line: { color: COLORS[k], width: cur ? 3 : 2, dash: DASH[k] }, name: `${sym} = ${fmtNum(val, 1)}${cur}${bad ? " — explosiva, oculta" : ""}`,
        visible: bad ? "legendonly" : true,
        hovertemplate: `${sym} = ${fmtNum(val, 1)}<br>t = %{x}<br>${label}: %{y:.3f}<extra></extra>` });
    });
    ann.push({ xref: `x${ax} domain`, yref: `y${ax} domain`, x: 0, y: 1.03, xanchor: "left", yanchor: "bottom",
      showarrow: false, font: { size: 12 },
      text: side ? `${label} según ${param === "rho_smooth" ? "ρ" : "φ_Icyc"}`
        : `${label} (${unit}) según ${param === "rho_smooth" ? "el suavizado ρ" : "el acelerador φ_Icyc"}` });
  });
  draw(el, traces, baseLayout({
    title: { text: `Efecto de ρ y φ_Icyc sobre la respuesta a un shock de ${d.shock}`, font: { size: 14 }, x: 0.01 },
    grid: side ? { rows: 1, columns: 2, pattern: "independent", xgap: 0.12 }
      : { rows: 2, columns: 1, pattern: "independent", roworder: "top to bottom", ygap: 0.3 },
    margin: { l: 56, r: 20, t: 60, b: 90 }, annotations: ann,
    xaxis: { ...AXIS, title: side ? { ...AXIS.title, text: "Periodo" } : undefined },
    yaxis: { ...AXIS, title: side ? { ...AXIS.title, text: unit } : undefined },
    xaxis2: { ...AXIS, title: { ...AXIS.title, text: "Periodo" } }, yaxis2: { ...AXIS },
  }));
}
