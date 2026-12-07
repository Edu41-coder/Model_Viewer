// Multipantalla: 1–4 paneles; cada uno elige sección, gráfico, modo y unidades.
import { renderExplain } from "./explain.js";
import { buildRequest, chartData, downloadBlob, downloadPng, fileStem, postExport, toCsv, unitsNote } from "./export.js";
import { effectiveUnits, escapeHtml, UNIT_OPTIONS } from "./format.js";
import { closedSection, openSection } from "./sections/macro.js";
import { potentialSection } from "./sections/potential.js";
import { dynamicSection, steadySection } from "./sections/steady_dynamic.js";

export const SECTIONS = [openSection, closedSection, steadySection, dynamicSection, potentialSection];
export const SECTION_BY_ID = Object.fromEntries(SECTIONS.map((s) => [s.id, s]));

const shells = [];          // nodos DOM persistentes de cada panel
const noticeOpen = [false, false, false, false];
const explainOpen = [false, false, false, false];   // desplegable «Explicación» (etapa 9)
const controlsOpen = [false, false, false, false];  // controles plegables con 3–4 paneles
const SHORT_LABEL = { open: "1 · Abierta", closed: "2 · Cerrada", steady: "3 · Est. estac.", dynamic: "4 · Dinámica",
  potential: "5 · PIB pot." };

function panelKey(state, i) {
  const p = state.panels[i];
  return [p.section, p.chart, p.mode, JSON.stringify(p.units), state.presetId, state.layout,
    state.potential.route, state.labor_mode].join("|");
}

function buildShell(i) {
  const root = document.createElement("section");
  root.className = "panel";
  root.innerHTML = `<div class="banner-synthetic hidden"></div><div class="panel-top"><div class="panel-head"></div>
    <div class="panel-controls"></div></div><div class="panel-body"><div class="chart"></div></div>
    <div class="panel-explain"></div>
    <div class="panel-foot"><div class="foot-extra"></div><div class="notices hidden"></div></div>`;
  return {
    root, key: null,
    banner: root.querySelector(".banner-synthetic"), head: root.querySelector(".panel-head"),
    controls: root.querySelector(".panel-controls"), chart: root.querySelector(".chart"),
    footExtra: root.querySelector(".foot-extra"), notices: root.querySelector(".notices"),
    explain: root.querySelector(".panel-explain"),
  };
}

function buildHead(shell, i, state, store, ctx) {
  const p = state.panels[i];
  const sec = SECTION_BY_ID[p.section] || SECTIONS[0];
  shell.head.replaceChildren();
  const title = document.createElement("span");
  title.className = "title";
  const compact = state.layout >= 3;
  title.textContent = compact ? `P${i + 1}` : `Panel ${i + 1}`;
  title.title = `Panel ${i + 1}`;
  const secSel = document.createElement("select");
  secSel.setAttribute("aria-label", "Sección");
  secSel.title = "Sección";
  for (const s of SECTIONS) {
    const o = new Option(compact ? SHORT_LABEL[s.id] || s.label : s.label, s.id);
    o.title = s.label;
    secSel.append(o);
  }
  secSel.value = p.section;
  secSel.addEventListener("change", () => store.update((d) => {
    d.panels[i].section = secSel.value;
    d.panels[i].chart = SECTION_BY_ID[secSel.value].charts[0][0];
    if (secSel.value === "potential") d.panels[i].chart = { A: "a_sweep", B: "b_bars", C: "c_levels" }[d.potential.route];
  }));
  const chSel = document.createElement("select");
  chSel.setAttribute("aria-label", "Gráfico");
  for (const [id, label] of sec.charts) chSel.append(new Option(label, id));
  chSel.value = p.chart;
  chSel.addEventListener("change", () => store.update((d) => { d.panels[i].chart = chSel.value; }));
  shell.head.append(title, secSel, chSel);
  if (sec.modes) {
    const mSel = document.createElement("select");
    mSel.setAttribute("aria-label", "Régimen cambiario");
    for (const [v, t] of sec.modes) mSel.append(new Option(compact ? `TC ${t}` : `Tipo de cambio: ${t}`, v));
    mSel.title = "Régimen cambiario";
    mSel.value = p.mode;
    mSel.addEventListener("change", () => store.update((d) => { d.panels[i].mode = mSel.value; }));
    shell.head.append(mSel);
  }
  // unidades: anulación por panel
  const uDet = document.createElement("details");
  uDet.style.position = "relative";
  uDet.innerHTML = "<summary class=\"muted\" style=\"cursor:pointer\">Unidades</summary>";
  const box = document.createElement("div");
  box.style.cssText = "position:absolute;right:0;z-index:20;background:#fff;border:1px solid var(--border);border-radius:6px;padding:.4rem;display:grid;gap:.3rem;min-width:220px";
  for (const [key, opts] of Object.entries(UNIT_OPTIONS)) {
    const sel = document.createElement("select");
    sel.append(new Option(`${{ rates: "Tasas", flows: "Flujos", rer: "Tipo de cambio real" }[key]}: como el global`, "global"));
    for (const [v, t] of opts) sel.append(new Option(t, v));
    sel.value = p.units[key] || "global";
    sel.addEventListener("change", () => store.update((d) => { d.panels[i].units[key] = sel.value; }));
    box.append(sel);
  }
  uDet.append(box);
  const nBtn = document.createElement("button");
  nBtn.className = "small notice-btn none";
  nBtn.textContent = "Sin avisos";
  nBtn.addEventListener("click", () => {
    noticeOpen[i] = !noticeOpen[i];
    shell.notices.classList.toggle("hidden", !noticeOpen[i]);
  });
  shell.noticeBtn = nBtn;
  const xDet = exportMenu(shell, i, store, ctx, compact);
  // con 3–4 paneles los controles del gráfico se pliegan y se abren superpuestos (no restan alto)
  const cBtn = document.createElement("button");
  cBtn.className = "small controls-btn hidden";
  cBtn.type = "button";
  const syncCtl = () => {
    shell.root.classList.toggle("controls-open", controlsOpen[i]);
    cBtn.textContent = controlsOpen[i] ? "⚙ Cerrar controles" : "⚙ Controles";
    cBtn.setAttribute("aria-expanded", String(controlsOpen[i]));
  };
  cBtn.addEventListener("click", () => { controlsOpen[i] = !controlsOpen[i]; syncCtl(); });
  syncCtl();
  shell.controlsBtn = cBtn;
  shell.head.append(cBtn, uDet, xDet, nBtn);
}

/** Descriptor de un panel para las exportaciones (export.js). */
export function describePanel(i, state, ctx) {
  const sh = shells[i];
  const p = state.panels[i];
  const sec = SECTION_BY_ID[p.section] || SECTIONS[0];
  return {
    panel: i, section: sec.id, chart: p.chart, mode: sec.modes ? p.mode : (sec.id === "closed" ? "closed" : null),
    section_label: sec.label, chart_label: (sec.charts.find(([c]) => c === p.chart) || [p.chart, p.chart])[1],
    chartEl: sh.chart, notices: sh.noticeList || [], units_note: unitsNote(state, p),
    banner: sh.banner.classList.contains("hidden") ? "" : sh.banner.textContent,
    preset_id: state.presetId, preset_label: ctx.presets[state.presetId]?.label || state.presetId,
    scenarios: state.scenarios.filter((s) => s.enabled).map((s) => s.name).join(", "),
  };
}

/** Desplegable «Exportar» de un panel: CSV, Excel, PNG y PDF del gráfico. */
function exportMenu(shell, i, store, ctx, compact) {
  const det = document.createElement("details");
  det.className = "export-menu";
  det.innerHTML = `<summary class="muted" title="Exportar los datos o la imagen de este gráfico">${compact ? "Exportar" : "⤓ Exportar"}</summary>`;
  const box = document.createElement("div");
  box.className = "menu-box";
  const item = (label, title, fn) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.title = title;
    b.addEventListener("click", async () => {
      det.open = false;
      const state = store.get();
      const desc = describePanel(i, state, ctx);
      try { await fn(state, desc, b); } catch (e) { ctx.toast(`No se pudo exportar: ${e.message}`); }
    });
    box.append(b);
  };
  const hasData = (desc) => {
    const d = chartData(desc.chartEl);
    if (!d.series.length && !d.tables.length) throw new Error("el gráfico no tiene datos (¿falta pulsar «Calcular»?)");
    return d;
  };
  const csv = (flavor) => (state, desc) => {
    const data = hasData(desc);
    downloadBlob(new Blob([toCsv(desc, data, flavor)], { type: "text/csv;charset=utf-8" }), `${fileStem(desc)}.csv`);
  };
  const viaPython = (endpoint, kind, options, images, what) => async (state, desc) => {
    hasData(desc);
    ctx.toast(`Generando ${what}…`);
    const req = await buildRequest(state, ctx, [desc], kind, options, images);
    const name = await postExport(endpoint, req);
    ctx.toast(`Descargado: ${name}`);
  };
  item("Datos CSV (Excel en español)", "Separador «;» y coma decimal; se abre directamente en Excel configurado en español", csv("es"));
  item("Datos CSV (estándar)", "Separador «,» y punto decimal (R, Python, Stata…)", csv("std"));
  item("Datos Excel (.xlsx)", "Datos del gráfico, parámetros, escenarios y resultados recalculados con el motor Python",
    viaPython("export_xlsx.php", "xlsx", {}, false, "el Excel"));
  item("Imagen PNG", "Imagen del gráfico a doble resolución", (state, desc) => {
    if (!downloadPng(desc.chartEl, desc)) throw new Error("este gráfico es una tabla: expórtalo como CSV, Excel o PDF");
  });
  item("PDF del gráfico", "Una página apaisada con el gráfico (o la tabla), sus avisos y la calibración",
    viaPython("report_pdf.php", "chart_pdf", { explanations: false }, true, "el PDF"));
  item("PDF con la explicación", "El gráfico seguido de su explicación (ecuaciones, intuición, desplazamientos)",
    viaPython("report_pdf.php", "chart_pdf", { explanations: true }, true, "el PDF"));
  det.append(box);
  // un solo menú abierto a la vez; se cierra al hacer clic fuera
  det.addEventListener("toggle", () => {
    if (!det.open) return;
    const close = (ev) => { if (!det.contains(ev.target)) { det.open = false; document.removeEventListener("mousedown", close); } };
    document.addEventListener("mousedown", close);
  });
  return det;
}

function setNotices(shell, i, list) {
  shell.noticeList = list;
  const warn = list.filter((n) => n.severity !== "info").length;
  shell.noticeBtn.className = `small notice-btn${list.length ? "" : " none"}`;
  shell.noticeBtn.textContent = list.length ? `⚠ ${list.length} aviso${list.length > 1 ? "s" : ""}${warn ? "" : " (info)"}` : "Sin avisos";
  shell.noticeBtn.title = "Restricciones del modelo: se avisa sin bloquear (D-09)";
  shell.notices.innerHTML = list.map((n) => `<div class="notice ${n.severity === "error" ? "error" : n.severity}">
    ${escapeHtml(n.message)}${n.where?.length ? ` <em>(${escapeHtml(n.where.join(", "))})</em>` : ""}
    ${n.ref ? ` <code>ec./ref. ${escapeHtml(n.ref)}</code>` : ""}${n.value !== null && n.value !== undefined && Number.isFinite(n.value) ? ` <code>valor ${Number(n.value).toPrecision(4)}</code>` : ""}
    <code>${escapeHtml(n.code)}</code></div>`).join("");
  shell.notices.classList.toggle("hidden", !noticeOpen[i] || !list.length);
}

export function renderPanels(container, state, meta, store, ctx) {
  container.className = `l${state.layout}`;
  for (let i = 0; i < 4; i++) {
    if (!shells[i]) {
      shells[i] = buildShell(i);
      const idx = i;
      shells[i].root.addEventListener("mousedown", () => {
        if (store.get().focusedPanel !== idx) store.update((d) => { d.focusedPanel = idx; }, { soft: true, focusOnly: true });
      });
    }
    const sh = shells[i];
    if (i >= state.layout) { sh.root.remove(); continue; }
    if (!sh.root.isConnected || container.children[i] !== sh.root) container.append(sh.root);
    sh.root.classList.toggle("focused", state.layout > 1 && state.focusedPanel === i);
    if (meta.focusOnly) continue;
    const p = state.panels[i];
    // estado importado o antiguo: sección o gráfico desconocidos → valores por defecto
    if (!SECTION_BY_ID[p.section]) p.section = "open";
    const sec = SECTION_BY_ID[p.section];
    if (!sec.charts.some(([c]) => c === p.chart)) p.chart = sec.charts[0][0];
    if (sec.modes && !sec.modes.some(([m]) => m === p.mode)) p.mode = sec.modes[0][0];
    const view = {
      index: i, state, store, ctx, panel: p, chartEl: sh.chart, controlsEl: sh.controls,
      units: effectiveUnits(state.units, p.units),
      setNotices: (list) => setNotices(sh, i, list),
      setBanner: (text) => { sh.banner.textContent = text || ""; sh.banner.classList.toggle("hidden", !text); },
      setFoot: (html, bind) => { sh.footExtra.innerHTML = html; if (bind) bind(sh.footExtra); },
      toast: ctx.toast,
      rerenderAll: () => renderPanels(container, store.get(), { force: true }, store, ctx),
    };
    const key = panelKey(state, i);
    if (!meta.soft || key !== sh.key || meta.force) {
      sh.key = key;
      buildHead(sh, i, state, store, ctx);
      sh.controls.replaceChildren();
      sh.chart.classList.remove("tall");
      sh.chart.style.height = "";
      renderExplain(sh.explain, p.section, p.chart, explainOpen[i], (open) => {
        explainOpen[i] = open;
        // el gráfico cambia de alto al abrir o cerrar la explicación
        requestAnimationFrame(() => sh.chart.data && window.Plotly.Plots.resize(sh.chart));
      });
      view.setBanner(null);
      view.setFoot("");
      if (sec.controls) sec.controls(view);
      sh.controlsBtn.classList.toggle("hidden", state.layout < 3 || !sh.controls.children.length);
    }
    try {
      sec.draw(view);
    } catch (e) {
      console.error(e);
      view.setNotices([{ code: "ui", severity: "error", message: `Error al dibujar: ${e.message}`, where: [] }]);
    }
  }
  // Plotly necesita recalcular tamaños cuando cambia la disposición
  if (!meta.soft) requestAnimationFrame(() => shells.forEach((s) => s?.root.isConnected && s.chart.data && window.Plotly.Plots.resize(s.chart)));
}
