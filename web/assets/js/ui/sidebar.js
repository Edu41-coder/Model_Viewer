// Panel lateral: deslizadores de parámetros (agrupados) y shocks por escenario.
import { PARAM_DEFAULTS, SHOCK_NAMES } from "../engine/params.js";
import { displayScale, escapeHtml, fmtNum } from "./format.js";
import { SCENARIO_STYLES } from "./store.js";
import { ACCOUNTS_DEFAULTS } from "../engine/accounts.js";

const STATUS_LABEL = {
  excel: "Excel", excel_derived: "Excel (derivado)", transformed: "Excel (1 − celda)",
  reconstructed: "reconstruido", paper: "paper", default: "por defecto", coherent: "coherente (D-17)",
  sheet_formula: "fórmula de la hoja", estimated: "estimado", data: "datos", potential: "PIB potencial",
  assumed: "supuesto", macronia: "Macronia",
};

// Orden de los grupos en la barra lateral (CLAUDE.md: estructurales, política, fiscal, externo, shocks)
const GROUP_ORDER = ["long_run", "households", "investment", "supply", "monetary", "external",
                     "credit", "dynamic"];
const SHOCK_RANGE = [-0.1, 0.1, 0.001];

function tex(latex) {
  const span = document.createElement("span");
  try { window.katex.render(latex, span, { throwOnError: false }); } catch { span.textContent = latex; }
  return span;
}

function effective(p, name) {
  if (name === "tau_cyc" && p.tau_cyc === null) return p.tau;
  if (name === "pi_ext_bar" && p.pi_ext_bar === null) return p.pi_star;
  return p[name];
}

/** Crea una fila de deslizador. get/set trabajan en unidades internas. */
function sliderRow({ id, latex, label, desc, kind, range, value, refValue, refStatus, refSource, eq,
                     onChange, onReset }) {
  const scale = displayScale(kind);
  let [min, max, step] = range || [-1, 1, 0.01];
  const v = value ?? 0;
  if (v < min || v > max) {                    // valor fuera del rango sugerido: se amplía
    const span = Math.max(Math.abs(v) * 0.5, step * 10);
    min = Math.min(min, v - span); max = Math.max(max, v + span);
  }
  const row = document.createElement("div");
  row.className = "param";
  row.dataset.param = id;
  const name = document.createElement("div");
  name.className = "name";
  name.title = `${desc || ""}${eq ? ` (ec. ${eq})` : ""}`;
  name.append(tex(latex), " ", document.createTextNode(label || id));
  if (refStatus) {
    const b = document.createElement("span");
    b.className = `badge ${refStatus}`;
    b.textContent = STATUS_LABEL[refStatus] || refStatus;
    b.title = refSource || "";
    name.append(b);
  }
  const num = document.createElement("input");
  num.type = "number";
  num.step = String(step * scale);
  num.value = +(v * scale).toPrecision(8);
  num.setAttribute("aria-label", label || id);
  const reset = document.createElement("button");
  reset.className = "small";
  reset.textContent = "↺";
  reset.title = "Restablecer al valor del preset";
  const rng = document.createElement("input");
  rng.type = "range";
  rng.min = String(min); rng.max = String(max); rng.step = String(step);
  rng.value = String(v);
  rng.setAttribute("aria-label", label || id);
  const ref = document.createElement("div");
  ref.className = "ref";
  if (refValue !== undefined) {
    ref.textContent = `Valor del preset: ${refValue === null ? "(= valor por defecto)" : fmtNum(refValue * scale, 4)}${scale === 100 ? " %" : ""}`;
  }
  const changed = refValue !== undefined && refValue !== null && Math.abs((value ?? 0) - refValue) > 1e-12;
  row.classList.toggle("changed", changed);
  rng.addEventListener("input", () => {
    num.value = +(Number(rng.value) * scale).toPrecision(8);
    onChange(Number(rng.value));
  });
  num.addEventListener("change", () => {
    const x = Number(num.value) / scale;
    if (Number.isFinite(x)) { rng.value = String(x); onChange(x); }
  });
  reset.addEventListener("click", onReset);
  row.append(name, num, reset, rng, ref);
  return row;
}

export function renderSidebar(root, store, ctx) {
  const st = store.get();
  const preset = ctx.presets[st.presetId];
  const sym = ctx.symbols;
  root.replaceChildren();
  const openState = root._open || {};
  root._open = openState;

  // --------------------------------------------------------------- escenarios
  const scen = document.createElement("details");
  scen.className = "side-section";
  scen.open = openState.scen ?? true;
  scen.addEventListener("toggle", () => { openState.scen = scen.open; });
  scen.innerHTML = "<summary>Escenarios y shocks</summary>";
  const tabs = document.createElement("div");
  tabs.className = "scen-tabs";
  st.scenarios.forEach((s, k) => {
    const t = document.createElement("span");
    t.className = `scen-tab${k === st.activeScenario ? " active" : ""}${s.enabled ? "" : " off"}`;
    const sw = document.createElement("span");
    sw.className = "swatch";
    sw.style.borderTopColor = SCENARIO_STYLES[k].color;
    sw.style.borderTopStyle = { solid: "solid", dot: "dotted", dash: "dashed", dashdot: "dashed" }[SCENARIO_STYLES[k].dash];
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = s.enabled;
    cb.disabled = k === 0;
    cb.title = k === 0 ? "El escenario base siempre está activo" : "Mostrar este escenario";
    cb.addEventListener("click", (ev) => {
      ev.stopPropagation();
      store.update((d) => { d.scenarios[k].enabled = cb.checked; });
    });
    t.append(cb, sw, document.createTextNode(SCENARIO_STYLES[k].label));
    t.title = s.name;
    t.addEventListener("click", () => store.update((d) => { d.activeScenario = k; }));
    tabs.append(t);
  });
  scen.append(tabs);
  const k = st.activeScenario;
  const s = st.scenarios[k];
  const nameIn = document.createElement("input");
  nameIn.type = "text";
  nameIn.value = s.name;
  nameIn.style.width = "100%";
  nameIn.setAttribute("aria-label", "Nombre del escenario");
  nameIn.addEventListener("change", () => store.update((d) => { d.scenarios[k].name = nameIn.value.slice(0, 60); }));
  scen.append(nameIn);
  const hint = document.createElement("p");
  hint.className = "muted";
  hint.style.fontSize = ".78rem";
  hint.textContent = "Shocks del escenario seleccionado (en % de Y^P o en puntos porcentuales). " +
    "Los parámetros de abajo son comunes a todos los escenarios.";
  scen.append(hint);
  for (const n of SHOCK_NAMES) {
    const info = sym.shocks[n] || {};
    scen.append(sliderRow({
      id: n, latex: info.latex || n, label: info.label, desc: info.desc, kind: info.kind || "share",
      eq: info.eq, range: info.range || SHOCK_RANGE, value: s.shocks[n] ?? 0, refValue: 0,
      onChange: (x) => store.update((d) => {
        if (x === 0) delete d.scenarios[k].shocks[n]; else d.scenarios[k].shocks[n] = x;
      }, { soft: true }),
      onReset: () => store.update((d) => { delete d.scenarios[k].shocks[n]; }),
    }));
  }
  const clr = document.createElement("button");
  clr.textContent = "Quitar todos los shocks de este escenario";
  clr.addEventListener("click", () => store.update((d) => { d.scenarios[k].shocks = {}; }));
  scen.append(clr);
  root.append(scen);

  // --------------------------------------------------------------- parámetros
  const byGroup = {};
  for (const [n, info] of Object.entries(sym.params)) {
    if (!(n in PARAM_DEFAULTS)) continue;
    (byGroup[info.group] ||= []).push([n, info]);
  }
  for (const g of GROUP_ORDER) {
    if (!byGroup[g]) continue;
    const det = document.createElement("details");
    det.className = "side-section";
    det.open = openState[g] ?? (g !== "credit" && g !== "dynamic");
    det.addEventListener("toggle", () => { openState[g] = det.open; });
    det.innerHTML = `<summary>${escapeHtml(sym.groups[g] || g)}</summary>`;
    for (const [n, info] of byGroup[g]) {
      const ref = preset.params[n];
      det.append(sliderRow({
        id: n, latex: info.latex, label: info.label, desc: info.desc, kind: info.kind, eq: info.eq,
        range: info.range, value: effective(st.params, n),
        refValue: ref ? ref.value : PARAM_DEFAULTS[n], refStatus: ref?.status, refSource: ref?.source,
        onChange: (x) => store.update((d) => { d.params[n] = x; }, { soft: true }),
        onReset: () => store.update((d) => {
          d.params[n] = ref ? ref.value : PARAM_DEFAULTS[n];
        }),
      }));
    }
    root.append(det);
  }

  // --------------------------------------------------------------- cuentas satélite (D-30)
  const acc = document.createElement("details");
  acc.className = "side-section";
  acc.open = openState.accounts ?? false;
  acc.addEventListener("toggle", () => { openState.accounts = acc.open; });
  acc.innerHTML = "<summary>Cuentas satélite y riesgo (hoja Macronia)</summary>";
  const note = document.createElement("p");
  note.className = "muted";
  note.style.fontSize = ".78rem";
  note.textContent = "Saldos iniciales y supuestos de las cuentas fiscales, del banco central, de la " +
    "balanza de pagos y del valor en riesgo (gráficos «BdP», «Deuda y reservas», «Fiscal y BC» y " +
    "«Riesgo externo» de la economía abierta). No afectan al equilibrio. Los que el preset no trae " +
    "son los de Macronia (D-30).";
  acc.append(note);
  const accRef = preset.accounts || {};
  for (const [g, glabel] of Object.entries(sym.accounts_groups || {})) {
    const h = document.createElement("div");
    h.className = "subgroup";
    h.textContent = glabel;
    acc.append(h);
    for (const [n, info] of Object.entries(sym.accounts || {})) {
      if (info.group !== g) continue;
      const ref = accRef[n];
      const refValue = ref ? ref.value : ACCOUNTS_DEFAULTS[n];
      acc.append(sliderRow({
        id: n, latex: info.latex, label: info.label, desc: info.desc, kind: info.kind, range: info.range,
        value: st.accounts?.[n] ?? refValue, refValue,
        refStatus: ref?.status || "macronia", refSource: ref?.source || "Valor de la hoja Macronia (D-30)",
        onChange: (x) => store.update((d) => { d.accounts[n] = x; }, { soft: true }),
        onReset: () => store.update((d) => { d.accounts[n] = refValue; }),
      }));
    }
  }
  root.append(acc);
}
