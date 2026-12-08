// Arranque de la interfaz (etapa 7): barra superior, barra lateral y paneles.
import { UNIT_OPTIONS } from "./format.js";
import { buildRequest, chartData, postExport, toCsv } from "./export.js";
import { describePanel, renderPanels, SECTION_BY_ID, SECTIONS } from "./panels.js";
import { renderSidebar } from "./sidebar.js";
import { countryGroup, openManager, openWizard, showPendingToast } from "./countries.js";
import { createStore, defaultState, presetValues, sanitize, STORAGE_KEY } from "./store.js";

const boot = JSON.parse(document.getElementById("mv-boot").textContent);
// D-31: primero los países guardados (por nombre), después los presets del paper
const PRESET_ORDER = ["paper_open", "paper_closed", "fixed_er", "macronia_expanded"];
const countryIds = Object.keys(boot.presets).filter((p) => boot.presets[p].country)
  .sort((a, b) => boot.presets[a].label.localeCompare(boot.presets[b].label, "es"));
const presetIds = [...countryIds, ...PRESET_ORDER.filter((p) => boot.presets[p]),
  ...Object.keys(boot.presets).filter((p) => !PRESET_ORDER.includes(p) && !countryIds.includes(p))];

function toast(text) {
  const t = document.createElement("div");
  t.className = "toast";
  t.textContent = text;
  document.body.append(t);
  setTimeout(() => t.remove(), 4500);
}

const ctx = { presets: boot.presets, symbols: boot.symbols, toast };

let initial = null;
try { initial = sanitize(JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"), boot.presets); } catch { initial = null; }
const store = createStore(initial || defaultState(boot.presets, presetIds.includes("paper_open") ? "paper_open" : presetIds[0]));

/** Carga un preset (parámetros, escenarios y unidades), sin preguntar. */
function applyPreset(id, { quiet = false } = {}) {
  if (!boot.presets[id]) return;
  const fresh = defaultState(boot.presets, id);
  store.update((d) => {
    const out = { ...d, presetId: id, params: fresh.params, deep: fresh.deep, accounts: fresh.accounts,
      labor_mode: fresh.labor_mode, scenarios: fresh.scenarios, activeScenario: fresh.activeScenario,
      units: { ...d.units, currency: fresh.units.currency } };
    if (boot.presets[id].country) out.country = boot.presets[id].country.iso3;   // D-31
    delete out.pendingPreset;
    return out;
  });
  if (!quiet) toast(`Preset «${boot.presets[id].label}» cargado.`);
}
ctx.applyPreset = applyPreset;
ctx.openCountryWizard = () => openWizard(store, ctx);
// D-31: tras guardar o borrar un país la página se recarga con el preset que haya que aplicar
if (store.get().pendingPreset) {
  const id = store.get().pendingPreset;
  if (boot.presets[id]) applyPreset(id, { quiet: true });
  else store.update((d) => { delete d.pendingPreset; });
}
showPendingToast(toast);

// ------------------------------------------------------------------ barra superior
function seg(options, value, onPick, label) {
  const s = document.createElement("span");
  s.className = "seg";
  s.setAttribute("role", "group");
  s.setAttribute("aria-label", label);
  for (const [v, t, title] of options) {
    const b = document.createElement("button");
    b.textContent = t;
    if (title) b.title = title;
    b.className = v === value ? "on" : "";
    b.setAttribute("aria-pressed", String(v === value));
    b.addEventListener("click", () => onPick(v));
    s.append(b);
  }
  return s;
}

function group(label, ...els) {
  const g = document.createElement("span");
  g.className = "group";
  const l = document.createElement("span");
  l.className = "lbl";
  l.textContent = label;
  g.append(l, ...els);
  return g;
}

function renderTopbar(root, state) {
  root.replaceChildren();
  const h = document.createElement("h1");
  h.textContent = "Model_Viewer · Tanner (2017)";
  h.title = "The Algebraic Galaxy of Simple Macroeconomic Models: A Hitchhiker's Guide (IMF WP/17/123)";
  const fp = state.focusedPanel < state.layout ? state.focusedPanel : 0;
  const short = { open: "Abierta", closed: "Cerrada", steady: "Est. estacionario", dynamic: "Dinámica", potential: "PIB potencial" };
  const secSeg = seg(SECTIONS.map((s) => [s.id, short[s.id], s.label]), state.panels[fp].section, (v) => store.update((d) => {
    d.panels[fp].section = v;
    d.panels[fp].chart = v === "potential" ? { A: "a_sweep", B: "b_bars", C: "c_levels" }[d.potential.route] : SECTION_BY_ID[v].charts[0][0];
  }), "Sección");
  const laySeg = seg([[1, "1"], [2, "2"], [3, "3"], [4, "4"]], state.layout, (v) => store.update((d) => { d.layout = v; }), "Número de paneles");
  const pre = document.createElement("select");
  pre.setAttribute("aria-label", "Preset de calibración");
  for (const id of presetIds) pre.append(new Option(boot.presets[id].label || id, id));
  pre.value = state.presetId;
  pre.addEventListener("change", () => {
    if (!confirm("Al cambiar de preset se sustituyen los parámetros y los escenarios por los del preset. ¿Continuar?")) {
      pre.value = store.get().presetId; return;
    }
    applyPreset(pre.value);
  });
  const unitSel = (key, label) => {
    const s = document.createElement("select");
    s.setAttribute("aria-label", label);
    for (const [v, t] of UNIT_OPTIONS[key]) s.append(new Option(t, v));
    s.value = state.units[key];
    s.addEventListener("change", () => store.update((d) => { d.units[key] = s.value; }));
    return s;
  };
  const cur = document.createElement("input");
  cur.type = "text"; cur.value = state.units.currency; cur.style.width = "11rem";
  cur.setAttribute("aria-label", "Etiqueta de moneda");
  cur.addEventListener("change", () => store.update((d) => { d.units.currency = cur.value.slice(0, 40); }));

  const exp = document.createElement("button");
  exp.textContent = "Exportar escenarios";
  exp.title = "Descarga un JSON con parámetros, escenarios y disposición";
  exp.addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(store.get(), null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `model_viewer_${store.get().presetId}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const imp = document.createElement("button");
  imp.textContent = "Importar";
  const file = document.createElement("input");
  file.type = "file"; file.accept = "application/json,.json"; file.hidden = true;
  imp.addEventListener("click", () => file.click());
  file.addEventListener("change", async () => {
    try {
      const s = sanitize(JSON.parse(await file.files[0].text()), boot.presets);
      if (!s) throw new Error("versión o preset no reconocidos");
      store.replace(s);
      toast("Escenarios importados.");
    } catch (e) { toast(`No se pudo importar: ${e.message}`); }
    file.value = "";
  });
  const rst = document.createElement("button");
  rst.textContent = "Restablecer";
  rst.title = "Vuelve a los valores del preset actual";
  rst.addEventListener("click", () => {
    if (!confirm("¿Restablecer parámetros, escenarios y disposición a los valores del preset?")) return;
    store.replace(defaultState(boot.presets, store.get().presetId));
  });
  const rep = document.createElement("button");
  rep.textContent = "Informe PDF / Excel…";
  rep.title = "Informe PDF con parámetros, escenarios, resultados, gráficos y explicaciones; o un Excel con todos los paneles";
  rep.addEventListener("click", openReportDialog);
  // Help menu: user manual, test walkthrough, paper notes and full error list (whitelisted in ayuda.html)
  const helpMenu = document.createElement("details");
  helpMenu.className = "export-menu help-menu";
  helpMenu.innerHTML = `<summary title="Manuales y notas sobre el paper">Ayuda ▾</summary>
    <div class="menu-box">${[
      ["ayuda.html?doc=manual", "Manual de usuario", "Cómo usar la aplicación"],
      ["ayuda.html?doc=test", "Manual de test", "Recorrido guiado para comprobar la aplicación, con valores esperados"],
      ["notas.html", "Notas sobre el paper", "Erratas del paper y de las hojas Excel, con su corrección"],
      ["ayuda.html?doc=errores", "Lista de errores", "Lista exhaustiva de errores de todas las procedencias"],
      ["ayuda.html?doc=decisiones", "Decisiones (D-xx)", "Registro técnico de las decisiones de modelización D-01 a D-33"],
      ["ayuda.html?doc=desarrollo", "Errores del desarrollo", "Registro de errores propios del desarrollo y su corrección"],
    ].map(([href, text, title]) => `<a href="${href}" title="${title}">${text}</a>`).join("")}</div>`;
  helpMenu.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => { helpMenu.open = false; }));
  document.addEventListener("click", (e) => { if (!helpMenu.contains(e.target)) helpMenu.open = false; });

  root.append(h, group("Sección (panel activo):", secSeg), group("Paneles:", laySeg), countryGroup(store, ctx), group("Preset:", pre),
    group("Unidades:", unitSel("rates", "Tasas"), unitSel("flows", "Flujos"), unitSel("rer", "Tipo de cambio real"), cur),
    group("", rep, exp, imp, file, rst, helpMenu));
}

// ------------------------------------------------------------------ informe (etapa 10)
const REPORT_OPTS = [
  ["cover", "Portada (calibración, escenarios y comprobación de paridad JS–Python)", true],
  ["params", "Parámetros (valor actual y del preset)", true],
  ["scenarios", "Escenarios (shocks)", true],
  ["results", "Resultados por régimen, descomposición del gap y avisos", true],
  ["charts", "Gráficos de los paneles visibles", true],
  ["explanations", "Explicación de cada gráfico (ecuaciones e intuición)", true],
  ["notes", "Notas sobre el paper (erratas)", false],
];
let reportOpts = Object.fromEntries(REPORT_OPTS.map(([k, , v]) => [k, v]));

function openReportDialog() {
  const dlg = document.createElement("dialog");
  dlg.className = "report-dlg";
  const st = store.get();
  dlg.innerHTML = `<h2>Informe PDF y Excel</h2>
    <p class="muted">Incluye los ${st.layout} panel${st.layout > 1 ? "es" : ""} visible${st.layout > 1 ? "s" : ""} con sus gráficos
    tal como se ven, en las unidades elegidas. Los resultados se recalculan con el motor Python de referencia.</p>`;
  const boxes = {};
  for (const [k, label] of REPORT_OPTS) {
    const l = document.createElement("label");
    const c = document.createElement("input");
    c.type = "checkbox"; c.checked = reportOpts[k];
    boxes[k] = c;
    l.append(c, " ", label);
    dlg.append(l);
  }
  const actions = document.createElement("div");
  actions.className = "actions";
  const mk = (text, cls) => { const b = document.createElement("button"); b.type = "button"; b.textContent = text; if (cls) b.className = cls; actions.append(b); return b; };
  const cancel = mk("Cerrar");
  const xls = mk("Excel de todos los paneles");
  const pdf = mk("Generar informe PDF", "primary");
  dlg.append(actions);
  document.body.append(dlg);
  const busy = (on) => [xls, pdf].forEach((b) => { b.disabled = on; });
  const run = async (endpoint, kind, images, what) => {
    reportOpts = Object.fromEntries(Object.entries(boxes).map(([k, c]) => [k, c.checked]));
    const state = store.get();
    const descs = Array.from({ length: state.layout }, (_, i) => describePanel(i, state, ctx));
    busy(true);
    toast(`Generando ${what}…`);
    try {
      const req = await buildRequest(state, ctx, descs, kind, reportOpts, images && reportOpts.charts);
      toast(`Descargado: ${await postExport(endpoint, req)}`);
      dlg.close();
    } catch (e) {
      toast(`No se pudo generar ${what}: ${e.message}`);
    } finally { busy(false); }
  };
  cancel.addEventListener("click", () => dlg.close());
  xls.addEventListener("click", () => run("export_xlsx.php", "xlsx", false, "el Excel"));
  pdf.addEventListener("click", () => run("report_pdf.php", "report", true, "el informe"));
  dlg.addEventListener("close", () => dlg.remove());
  dlg.showModal();
}

// ------------------------------------------------------------------ ciclo de render
const topEl = document.getElementById("topbar");
const sideEl = document.getElementById("sidebar");
const panelsEl = document.getElementById("panels");
let frame = null;
let pendingMeta = null;

function render(state, meta) {
  if (!meta.soft || meta.focusOnly) renderTopbar(topEl, state);
  if (!meta.soft) renderSidebar(sideEl, store, ctx);
  renderPanels(panelsEl, state, meta, store, ctx);
}

store.subscribe((state, meta) => {
  // agrupa los cambios de un mismo fotograma (deslizadores): basta un redibujado
  pendingMeta = pendingMeta ? { soft: pendingMeta.soft && meta.soft, focusOnly: pendingMeta.focusOnly && meta.focusOnly } : meta;
  if (frame) return;
  frame = requestAnimationFrame(() => {
    const m = pendingMeta;
    frame = null; pendingMeta = null;
    render(store.get(), m);
  });
});

render(store.get(), {});
window.addEventListener("resize", () => panelsEl.querySelectorAll(".chart").forEach((c) => c.data && window.Plotly.Plots.resize(c)));
// depuración y pruebas automáticas (web/tests/export_test.html)
window.__mv = { store, presetValues, ctx, describePanel, buildRequest, chartData, toCsv,
  openWizard: () => openWizard(store, ctx), openManager: () => openManager(store, ctx),
  renderNow: (meta = { soft: true }) => render(store.get(), meta) };
