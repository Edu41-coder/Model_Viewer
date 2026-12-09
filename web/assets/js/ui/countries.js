// Países (D-31, etapa 13.6): selector «País», asistente de importación en 5 pasos y
// «Gestionar países». Todo pasa por web/api/countries.php (engine/countries/api.py).
// Tras guardar o borrar un país la página se recarga: los presets de los países se incrustan
// en index.php y así la lista queda siempre al día.
import { escapeHtml, fmtNum } from "./format.js";
import { openImportData } from "./import_data.js";

const API = "api/countries.php";
const TOAST_KEY = "model_viewer.toast";

export async function api(req) {
  const r = await fetch(API, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req) });
  let data;
  try { data = await r.json(); } catch { throw new Error(`Respuesta no válida del servidor (${r.status})`); }
  if (!data.ok) throw new Error(data.error || `Error ${r.status}`);
  return data.result;
}

/** Descarga el zip de un país (la API lo envía como fichero binario). */
export async function exportCountry(iso3) {
  const r = await fetch(API, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "export", iso3 }) });
  if (!r.ok) {
    let msg = `Error ${r.status}`;
    try { msg = (await r.json()).error || msg; } catch { /* binario o vacío */ }
    throw new Error(msg);
  }
  const blob = await r.blob();
  const name = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "")?.[1] || `pais_${iso3}.zip`;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  return name;
}

let listCache = null;
let listPromise = null;
export function loadList(force = false) {
  if (force) { listCache = null; listPromise = null; }
  if (listCache) return Promise.resolve(listCache);
  if (!listPromise) {
    listPromise = api({ action: "list" }).then((r) => { listCache = r; return r; })
      .catch((e) => { listPromise = null; throw e; });
  }
  return listPromise;
}
export const cachedList = () => listCache;

/** Mensaje que sobrevive a la recarga de la página (se muestra al arrancar). */
export function showPendingToast(toast) {
  const t = sessionStorage.getItem(TOAST_KEY);
  if (t) { sessionStorage.removeItem(TOAST_KEY); setTimeout(() => toast(t), 300); }
}

/** Recarga la página con un mensaje para el arranque (p. ej. tras guardar datos importados). */
export function reloadWithMessage(message) {
  if (message) sessionStorage.setItem(TOAST_KEY, message);
  location.reload();
}

function reloadWith(store, mutate, message) {
  const st = structuredClone(store.get());
  mutate(st);
  // el preset pendiente (p. ej. el del país recién guardado) existirá tras recargar
  if (st.pendingPreset) st.presetId = st.pendingPreset;
  store.saveForReload(st);                             // sin dibujarlo aquí: ese preset aún no existe
  if (message) sessionStorage.setItem(TOAST_KEY, message);
  location.reload();
}

const kb = (b) => (b >= 1048576 ? `${fmtNum(b / 1048576, 1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

export function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "on") for (const [ev, f] of Object.entries(v)) e.addEventListener(ev, f);
    else if (k === "dataset") Object.assign(e.dataset, v);
    else if (k in e) e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.filter((x) => x !== null && x !== undefined && x !== false));
  return e;
}

// ------------------------------------------------------------------ usar un país

/** Pasa a un país: datos de la sección 5 y, si se acepta, su calibración (secciones 1–4). */
export function useCountry(store, ctx, c, { askPreset = true } = {}) {
  const preset = c.preset_id && ctx.presets[c.preset_id] ? c.preset_id : null;
  const st = store.get();
  let loadPreset = false;
  if (preset && preset !== st.presetId && askPreset) {
    loadPreset = confirm(`¿Cargar también la calibración de ${c.name} en las secciones 1–4?\n\n` +
      "Se sustituyen los parámetros y los escenarios por los del preset del país. " +
      "Si respondes «Cancelar», solo cambian los datos de la sección 5 (PIB potencial).");
  }
  const ds = `countries/${c.iso3}/${c.default_dataset || c.datasets[0]}`;
  store.update((d) => {
    d.country = c.iso3;
    d.potential.dataset = ds; d.potential.b_dataset = ds;
    d.potential.alpha = ""; d.potential.start = ""; d.potential.end = ""; d.potential.b_period = "";
  });
  if (loadPreset) ctx.applyPreset(preset);
  else ctx.toast(`País: ${c.name}. Los datos de la sección 5 son ahora los de ${c.name}.` +
    (preset ? "" : " No tiene calibración propia: las secciones 1–4 siguen con el preset actual."));
}

// ------------------------------------------------------------------ barra superior

export function countryGroup(store, ctx) {
  const wrap = el("span", { className: "group country-group" }, el("span", { className: "lbl" }, "País:"));
  const sel = el("select", { "aria-label": "País (datos de la sección 5 y calibración)" });
  sel.append(new Option("cargando…", ""));
  sel.disabled = true;
  const imp = el("button", { textContent: "Importar…", title: "Importar los datos de otro país (descarga por código ISO3 o CSV)",
    on: { click: () => openWizard(store, ctx) } });
  const man = el("button", { textContent: "Gestionar…", title: "Ver, exportar, recalibrar o borrar los países guardados",
    on: { click: () => openManager(store, ctx) } });
  wrap.append(sel, imp, man);
  loadList().then((L) => {
    sel.replaceChildren();
    const st = store.get();
    if (!L.countries.length) {
      sel.append(new Option("— ninguno —", ""));
    } else {
      if (!L.countries.some((c) => c.iso3 === st.country)) sel.append(new Option("— elige —", ""));
      for (const c of L.countries) sel.append(new Option(`${c.name} (${c.iso3})`, c.iso3));
      sel.value = L.countries.some((c) => c.iso3 === st.country) ? st.country : "";
      sel.disabled = false;
    }
    sel.addEventListener("change", () => {
      const c = L.countries.find((x) => x.iso3 === sel.value);
      if (c) useCountry(store, ctx, c);
    });
  }).catch((e) => { sel.replaceChildren(new Option("sin conexión", "")); sel.title = e.message; });
  return wrap;
}

// ------------------------------------------------------------------ informe de validación

const LEVEL = { error: ["Error", "err"], warning: ["Aviso", "warn"], info: ["Información", "info"] };
const STAGE = { estructura: "Estructura", plausibilidad: "Plausibilidad", modelo: "Coherencia con el modelo" };
const METHOD_NAMES = { filtros: "HP y tendencias", production: "Función de producción", kalman: "Kalman",
  kalman_phillips: "Kalman con Phillips", route_B: "Vía B" };

export function reportView(rep, calibration) {
  const box = el("div", { className: "val-report" });
  if (!rep) return box;
  const c = rep.counts;
  box.append(el("p", { className: rep.ok ? "val-ok" : "val-bad" },
    rep.ok ? "✔ Sin errores: los datos se pueden guardar." : "✖ Hay errores: corrígelos antes de guardar.",
    ` (${c.error} error${c.error === 1 ? "" : "es"}, ${c.warning} aviso${c.warning === 1 ? "" : "s"}, ${c.info} nota${c.info === 1 ? "" : "s"})`));
  const ds = Object.entries(rep.datasets || {});
  if (ds.length) {
    const t = el("table", { className: "data compact" });
    t.innerHTML = `<thead><tr><th>Serie</th><th>Periodos</th>${Object.values(METHOD_NAMES).map((m) => `<th>${m}</th>`).join("")}</tr></thead>`;
    const tb = el("tbody");
    for (const [n, d] of ds) {
      tb.insertAdjacentHTML("beforeend", `<tr><td>${escapeHtml(n)} (${escapeHtml(d.frequency)})</td>
        <td>${escapeHtml(d.first)}–${escapeHtml(d.last)} (${d.n})</td>
        ${Object.keys(METHOD_NAMES).map((k) => `<td>${d.methods[k] ? "✔" : "—"}</td>`).join("")}</tr>`);
    }
    t.append(tb);
    box.append(el("div", { className: "table-scroll" }, t));
  }
  for (const lvl of ["error", "warning", "info"]) {
    const items = rep.items.filter((i) => i.level === lvl);
    if (!items.length) continue;
    const ul = el("ul", { className: `val-list ${LEVEL[lvl][1]}` });
    for (const i of items) {
      const where = [i.file, i.column && `columna ${i.column}`].filter(Boolean).join(", ");
      const li = el("li");
      li.innerHTML = `<b>${LEVEL[lvl][0]}</b> <span class="muted">[${STAGE[i.stage] || i.stage}${where ? ` · ${escapeHtml(where)}` : ""}]</span>
        ${escapeHtml(i.message)}${i.periods ? ` <span class="muted">(${escapeHtml(i.periods.join(", "))})</span>` : ""}
        ${i.hint ? `<div class="hint">→ ${escapeHtml(i.hint)}</div>` : ""}`;
      ul.append(li);
    }
    box.append(ul);
  }
  if (calibration) {
    box.append(el("p", {}, el("b", {}, "Calibración de prueba: "),
      `${calibration.label}. Estimados con los datos: ${calibration.estimated.join(", ") || "ninguno"}. ` +
      `Del paper o de Macronia: ${calibration.paper.join(", ") || "ninguno"}.`));
  }
  return box;
}

// ------------------------------------------------------------------ asistente

// ------------------------------------------------------------------ tasa para r̄ (D-32)

// D-33 (a): regla para los flujos de un CSV mensual
const FLOWS_LABEL = { sum: "suma de los tres meses (flujos)", mean: "media de los tres meses (índices)" };
const FLOWS_HELP = "Y, C, G, I, Itot, X e IM: suma si son flujos del mes (millones en el mes); media si son "
  + "índices (p. ej. un índice de actividad). Las tasas y ratios se promedian y K toma el último mes. "
  + "Solo cuentan los trimestres completos; la aplicación guarda la serie trimestral.";
const RATE_LABEL = {
  auto: "Automática", policy: "Tasa de política monetaria (BIS)", deposit: "Tasa pasiva (depósitos)",
  lending: "Tasa activa", implied: "Implícita por la inversión observada", manual: "Valor manual",
};
const RATE_HELP = "r̄ es la tasa de interés real neutral: fija el capital de largo plazo (ec. 45) y es el " +
  "punto de referencia de la regla de Taylor (25) y de la IS (24). Automática: la tasa de política si hay al " +
  "menos 8 años con datos; si no, la pasiva; si no, la activa (D-32). La misma serie se usa en la " +
  "regresión de la inversión y en la vía B.";
const MARKET = ["policy", "deposit", "lending"];
const pct = (v, d = 2) => (v === null || v === undefined ? "—" : `${fmtNum(100 * v, d)} %`);

/** Opción que resuelve «automática» con la tabla de opciones (misma regla que calibrate.py). */
export function autoRate(options) {
  return MARKET.find((k) => (options?.[k]?.n || 0) >= 8) ?? MARKET.find((k) => options?.[k]?.n) ?? null;
}

/** Tabla comparativa de las opciones de r̄ con un botón de opción por fila. rb: resumen r_bar de la
 *  API (value, used, options, psi_data). Devuelve { node, value() → {r_bar_source, r_bar_manual} }. */
export function rateChooser(rb, current, manual) {
  const opts = rb?.options || {};
  const name = `rbar-${Math.random().toString(36).slice(2, 8)}`;
  const auto = autoRate(opts);
  const man = el("input", { type: "number", step: "0.1", value: manual != null ? +(100 * manual).toFixed(3) : "",
    style: "width:5.5rem", "aria-label": "r̄ manual en %" });
  const radios = {};
  const t = el("table", { className: "data compact rate-table" });
  t.innerHTML = `<thead><tr><th></th><th>Opción</th><th>r̄ real</th><th>Años (muestra)</th>
    <th>ψ de largo plazo</th></tr></thead>`;
  const tb = el("tbody");
  const row = (key, r, extra = "") => {
    const has = key === "manual" || (r && r.value !== null && r.value !== undefined);
    const rd = el("input", { type: "radio", name, value: key, checked: key === current, disabled: !has,
      "aria-label": RATE_LABEL[key] });
    radios[key] = rd;
    const tr = el("tr", { className: key === current ? "on" : "" });
    const years = r?.n ? `${r.n} (${r.sample?.[0]}–${r.sample?.[1]})` : (key === "implied" ? "ec. 45" : "—");
    tr.append(el("td", {}, rd), el("td", {}, RATE_LABEL[key] + extra),
      el("td", {}, key === "manual" ? man : pct(r?.value)),
      el("td", {}, key === "manual" ? "—" : years),
      el("td", {}, key === "manual" ? "—" : (r?.psi_ss != null ? fmtNum(r.psi_ss, 3) : "—")));
    tb.append(tr);
  };
  row("auto", auto ? opts[auto] : null, auto ? ` → ${RATE_LABEL[auto].toLowerCase()}` : " (sin tasas: 2 % del paper)");
  for (const k of [...MARKET, "implied"]) row(k, opts[k]);
  row("manual", null);
  radios.auto.disabled = false;                     // sin tasas: el 2 % del paper
  t.append(tb);
  man.addEventListener("input", () => { radios.manual.checked = true; });
  const node = el("div", { className: "rate-chooser" },
    el("div", { className: "table-scroll" }, t),
    el("p", { className: "hint" }, `ψ observada (inversión / PIB): ${rb?.psi_data != null ? fmtNum(rb.psi_data, 3) : "—"}. `,
      "Cuanto más se aleje la ψ de largo plazo de la observada, más descuadra el capital de estado estacionario. ",
      rb?.value != null ? `En uso: r̄ = ${pct(rb.value)}${rb.used ? ` (${RATE_LABEL[rb.used].toLowerCase()})` : ""}.` : ""),
    el("p", { className: "hint" }, RATE_HELP));
  return {
    node,
    value() {
      const src = Object.entries(radios).find(([, r]) => r.checked)?.[0] || current;
      if (src !== "manual") return { r_bar_source: src, r_bar_manual: null };
      const v = Number(man.value);
      if (man.value === "" || !Number.isFinite(v)) throw new Error("Escribe el valor de r̄ (en %, p. ej. 2).");
      if (v < -5 || v > 20) throw new Error("r̄ manual: entre −5 % y 20 %.");
      return { r_bar_source: "manual", r_bar_manual: v / 100 };
    },
  };
}

const STEPS = ["Origen", "Valores del modelo", "Verificación", "Países guardados", "Guardar"];
const FIELD_HELP = {
  name: "Nombre del país tal como se mostrará.",
  S_nominal: "Moneda local por USD. Solo sirve para convertir niveles a USD (tablas, cuentas satélite); no entra en las ecuaciones.",
  regime: "Régimen cambiario actual. «Flexible» usa las ec. 24–30; «fijo», la hoja de tipo fijo (sección 1).",
  breaks: "Años (o trimestres) de cambio de régimen u otras rupturas: los filtros se marcan cerca de esas fechas (D-14).",
  pi_star: "Meta de inflación del banco central o, si no la hay, la inflación de medio plazo.",
  start_suggested: "Primer año que usan los métodos de la sección 5 si no se elige otro.",
  alpha_suggested: "Participación del capital en la función de producción (Cobb-Douglas).",
  kalman_phillips: "Desactívalo si la inflación no responde a la brecha (p. ej. inflación cambiaria).",
  r_bar_source: "En la verificación, la calibración de prueba compara todas las opciones (D-32).",
};

export function openWizard(store, ctx) {
  const dlg = el("dialog", { className: "report-dlg country-dlg" });
  const head = el("div", { className: "wiz-steps" });
  const body = el("div", { className: "wiz-body" });
  const status = el("p", { className: "wiz-status muted", "aria-live": "polite" });
  const actions = el("div", { className: "actions" });
  dlg.append(el("h2", {}, "Importar los datos de un país"), head, body, status, actions);
  document.body.append(dlg);

  let step = 0;
  let draft = null;           // respuesta de la API (token, meta, extra, validation, files…)
  let calibration = null;
  let busy = false;
  const decisions = {};       // iso3 → "keep" | "delete"
  const exportFirst = {};     // iso3 → bool
  let confirmReplace = false;
  let doCalibrate = true;
  let useAfter = true;

  const setStatus = (t, cls = "") => { status.textContent = t || ""; status.className = `wiz-status ${cls || "muted"}`; };
  // Mientras dura una petición (descarga, subida, verificación…) se bloquean todos los controles del
  // asistente sin redibujarlo: así no se pierde lo escrito (código ISO3, nombre, ficheros elegidos) y no
  // se pueden lanzar descargas repetidas que sobrecarguen el servidor y las fuentes.
  function lock(on) {
    for (const c of dlg.querySelectorAll("input, select, textarea, button")) {
      if (on) { c.dataset.wasDisabled = c.disabled ? "1" : ""; c.disabled = true; }
      else if ("wasDisabled" in c.dataset) { c.disabled = c.dataset.wasDisabled === "1"; delete c.dataset.wasDisabled; }
    }
    dlg.classList.toggle("busy", on);
  }
  async function call(label, fn) {
    if (busy) return null;
    busy = true; setStatus(label); lock(true);
    try { const r = await fn(); setStatus(""); return r; } catch (e) { setStatus(e.message, "val-bad"); return null; }
    finally {
      busy = false;
      // En el paso 1 no se redibuja: si la petición falla, se conservan los datos escritos.
      if (step === 0) lock(false); else render();
    }
  }
  const btn = (text, onClick, cls = "", disabled = false) =>
    el("button", { type: "button", textContent: text, className: cls, disabled: disabled || busy, on: { click: onClick } });

  function close() {
    if (busy) return;           // no se cierra a mitad de una descarga
    if (draft && !confirm("¿Cerrar el asistente? Los datos importados y no guardados se descartarán.")) return;
    if (draft) api({ action: "discard", token: draft.token }).catch(() => {});
    draft = null;
    dlg.close();
  }
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  dlg.addEventListener("close", () => dlg.remove());

  function render() {
    head.replaceChildren(...STEPS.map((s, i) => el("span", { className: i === step ? "on" : i < step ? "done" : "" }, `${i + 1}. ${s}`)));
    body.replaceChildren();
    actions.replaceChildren();
    [renderSource, renderValues, renderReport, renderCurrent, renderSave][step]();
  }

  // ---------------------------------------------------------------- 1. origen
  let source = "download";
  function renderSource() {
    const tabs = el("div", { className: "seg wiz-tabs" });
    for (const [v, t] of [["download", "Descargar por código ISO3"], ["csv", "Subir CSV"], ["zip", "Restaurar una copia (zip)"]]) {
      tabs.append(el("button", { type: "button", textContent: t, className: v === source ? "on" : "",
        on: { click: () => { source = v; render(); } } }));
    }
    body.append(tabs);
    if (source === "download") {
      const iso = el("input", { type: "text", maxLength: 3, placeholder: "PER", className: "iso3",
        "aria-label": "Código ISO3 del país", on: { input: () => { iso.value = iso.value.toUpperCase().replace(/[^A-Z]/g, ""); } } });
      body.append(
        el("p", {}, "Se descargan del Banco Mundial (WDI), el FMI (WEO) y la Penn World Table las series anuales que necesita la aplicación. ",
          "La serie trimestral o mensual, si la tienes, se añade después como CSV (la mensual se convierte en trimestral)."),
        el("label", {}, "Código ISO 3166-1 alfa-3: ", iso),
        el("p", { className: "muted" }, "Ejemplos: PER (Perú), PRY (Paraguay), ARG (Argentina), CHL (Chile), COL (Colombia), ECU (Ecuador), MEX (México). ",
          "La primera descarga puede tardar ≈ 40 s (se guarda la Penn World Table para todos los países); las siguientes, ≈ 5 s."));
      actions.append(btn("Cancelar", close), btn("Descargar", async () => {
        if (!/^[A-Z]{3}$/.test(iso.value)) { setStatus("Escribe un código de tres letras (p. ej. PER).", "val-bad"); return; }
        const r = await call(`Descargando los datos de ${iso.value}…`, () => api({ action: "download", iso3: iso.value }));
        if (r) { draft = r; step = 1; render(); }
      }, "primary"));
      setTimeout(() => iso.focus(), 0);
    } else if (source === "csv") {
      const iso = el("input", { type: "text", maxLength: 3, className: "iso3", placeholder: "PRY",
        on: { input: () => { iso.value = iso.value.toUpperCase().replace(/[^A-Z]/g, ""); } } });
      const name = el("input", { type: "text", maxLength: 80, placeholder: "Paraguay" });
      const file = el("input", { type: "file", accept: ".csv,text/csv", multiple: true });
      const fl = flowsSelect();
      const tpl = el("a", { href: "#", textContent: "Descargar la plantilla CSV", on: { click: async (e) => {
        e.preventDefault();
        const t = await call("Preparando la plantilla…", () => api({ action: "template" }));
        if (!t) return;
        const a = el("a", { href: URL.createObjectURL(new Blob([t.csv], { type: "text/csv" })), download: "plantilla_pais.csv" });
        a.click();
      } } });
      body.append(
        el("label", {}, "Código ISO3: ", iso), el("label", {}, "Nombre: ", name),
        el("label", {}, "Ficheros CSV (uno por frecuencia; hasta 4): ", file),
        el("div", { className: "wiz-field" }, el("label", {}, "Si un CSV es mensual, sus flujos se agregan por: ", fl),
          el("div", { className: "hint" }, FLOWS_HELP)),
        el("ul", { className: "muted rules" },
          el("li", {}, "Separador: coma; decimales: punto; celdas vacías si falta un dato."),
          el("li", {}, "Primera columna «periodo»: 1995 (anual), 1995Q1 (trimestral) o 1995-01 / 1995M01 (mensual), consecutivos y en orden."),
          el("li", {}, "«Y» (PIB real) es obligatoria; las tasas van en fracción (0.05 = 5 %)."),
          el("li", {}, "Las líneas «# fuente:» y «# unidades:» se pueden escribir en el paso siguiente.")),
        el("p", {}, tpl));
      actions.append(btn("Cancelar", close), btn("Subir y verificar", async () => {
        if (!/^[A-Z]{3}$/.test(iso.value)) { setStatus("Escribe el código ISO3 del país (tres letras).", "val-bad"); return; }
        if (!file.files.length) { setStatus("Elige al menos un fichero CSV.", "val-bad"); return; }
        const files = [];
        for (const f of file.files) files.push({ name: f.name, text: await f.text(), flows: fl.value });
        const r = await call("Subiendo y verificando…", () => api({ action: "upload", iso3: iso.value, name: name.value, files }));
        if (r) { keepMonthly(r, files); draft = r; step = 1; render(); }
      }, "primary"));
    } else {
      const file = el("input", { type: "file", accept: ".zip,application/zip" });
      body.append(el("p", {}, "Restaura un país exportado antes desde «Gestionar países» (fichero pais_XXX_fecha.zip)."),
        el("label", {}, "Fichero zip: ", file));
      actions.append(btn("Cancelar", close), btn("Restaurar", async () => {
        if (!file.files.length) { setStatus("Elige el fichero zip.", "val-bad"); return; }
        const buf = new Uint8Array(await file.files[0].arrayBuffer());
        let bin = "";
        for (let i = 0; i < buf.length; i += 32768) bin += String.fromCharCode(...buf.subarray(i, i + 32768));
        const r = await call("Leyendo la copia…", () => api({ action: "upload_package", zip_b64: btoa(bin) }));
        if (r) { draft = r; step = 1; render(); }
      }, "primary"));
    }
  }

  // ---------------------------------------------------------------- series mensuales (D-33 a)
  // Python convierte un CSV mensual en trimestral al subirlo y solo guarda el resultado; el texto
  // mensual se conserva aquí, mientras el asistente está abierto, para poder cambiar la regla de
  // los flujos (suma ↔ media) sin volver a elegir el fichero.
  const monthlySrc = {};                 // "trimestral.csv" → {name, text}
  function flowsSelect(value = "sum") {
    const s = el("select", { "aria-label": "Agregación de los flujos mensuales" });
    for (const [v, t] of Object.entries(FLOWS_LABEL)) s.append(new Option(t, v));
    s.value = value;
    return s;
  }
  function keepMonthly(r, files) {
    for (const f of files) {
      const target = r.added?.[f.name.slice(0, 80)];
      if (target && r.aggregated?.[f.name.slice(0, 80)]) monthlySrc[target] = { name: f.name, text: f.text };
      else if (target) delete monthlySrc[target];
    }
  }
  function aggregationBox() {
    const aggs = Object.entries(draft.extra?.aggregations || {}).filter(([n]) => draft.files[n]);
    if (!aggs.length) return null;
    const fs = el("fieldset", { className: "agg-fs" }, el("legend", {}, "Series convertidas de mensual a trimestral (D-33)"));
    for (const [n, a] of aggs) {
      const src = monthlySrc[n];
      const sel = flowsSelect(a.flows);
      sel.disabled = !src || busy;
      sel.addEventListener("change", async () => {
        await saveValues(false);
        const files = [{ name: src.name, text: src.text, flows: sel.value, dataset: n.replace(/\.csv$/, "") }];
        const r = await call("Volviendo a agregar…", () => api({ action: "upload", token: draft.token, files }));
        if (r) { keepMonthly(r, files); draft = r; render(); }
      });
      fs.append(el("div", { className: "wiz-field" },
        el("b", {}, `${n} ← ${a.source}`),
        el("ul", { className: "muted rules" }, ...(a.text || []).map((t) => el("li", {}, t))),
        el("label", {}, "Flujos: ", sel),
        src ? null : el("span", { className: "hint" }, " Para cambiarlo, vuelve a subir el fichero mensual.")));
    }
    return fs;
  }

  // ---------------------------------------------------------------- 2. valores del modelo
  const form = {};
  function renderValues() {
    const m = draft.meta, sug = draft.extra?.suggestions || {};
    const field = (key, label, input, help) => {
      form[key] = input;
      return el("div", { className: "wiz-field" }, el("label", {}, label, input),
        (sug[key] || help) && el("div", { className: "hint" }, [sug[key] && `Sugerencia: ${sug[key]}.`, help].filter(Boolean).join(" ")));
    };
    const txt = (v, w = "14rem", max = 80) => el("input", { type: "text", value: v ?? "", maxLength: max, style: `width:${w}` });
    const num = (v, step = "any", w = "8rem") => el("input", { type: "number", value: v ?? "", step, style: `width:${w}` });
    const freqs = [...new Set(Object.values(draft.files).map((f) => f.frequency).filter(Boolean))];
    const reg = el("select");
    for (const [v, t] of [["flexible", "flexible"], ["fixed", "fijo"]]) reg.append(new Option(t, v));
    reg.value = m.regime?.current || "flexible";
    const kp = el("input", { type: "checkbox", checked: m.kalman_phillips !== false });
    const rsel = el("select");
    for (const [k, t] of Object.entries(RATE_LABEL)) rsel.append(new Option(t, k));
    rsel.value = m.r_bar_source || "lending";
    const def = el("select");
    for (const n of Object.keys(draft.files)) def.append(new Option(n.replace(/\.csv$/, ""), n.replace(/\.csv$/, "")));
    def.value = m.default_dataset;
    body.append(
      el("p", { className: "muted" }, `País: ${m.iso3}. Series: ${Object.entries(draft.files).map(([n, f]) => `${n} (${f.frequency || "?"}, ${kb(f.bytes)})`).join("; ")}.`),
      draft.extra?.missing?.length ? el("p", { className: "hint warnbox" }, `Sin datos en la fuente: ${draft.extra.missing.join("; ")}.`) : null,
      el("fieldset", {}, el("legend", {}, "País y moneda"),
        field("name", "Nombre: ", txt(m.name), FIELD_HELP.name),
        field("code", "Código de moneda (ISO 4217): ", txt(m.currency?.code, "5rem", 3)),
        field("symbol", "Símbolo: ", txt(m.currency?.symbol, "5rem", 6)),
        field("units", "Unidades de los niveles: ", txt(m.currency?.units, "18rem")),
        field("base_year", "Año base de los volúmenes: ", num(m.base_year, 1, "6rem")),
        field("S_nominal", "Tipo de cambio nominal: ", num(m.S_nominal), FIELD_HELP.S_nominal)),
      el("fieldset", {}, el("legend", {}, "Régimen y rupturas"),
        field("regime", "Régimen cambiario actual: ", reg, FIELD_HELP.regime),
        field("since", "En vigor desde (opcional): ", el("input", { type: "date", value: m.regime?.since || "" })),
        field("note", "Descripción (opcional): ", txt(m.regime?.note, "22rem", 300)),
        ...freqs.map((f) => field(`breaks_${f}`, `Rupturas (${f}): `, txt((m.breaks?.[f] || []).join(", "), "14rem", 200),
          f === "anual" ? "Formato: 2012, 2026." : "Formato: 2011Q4, 2026Q3.")),
        freqs.length ? null : el("p", { className: "muted" }, "—")),
      el("fieldset", {}, el("legend", {}, "Valores para los métodos y la calibración"),
        field("pi_star", "π* (%): ", num(m.pi_star != null ? +(100 * m.pi_star).toFixed(4) : "", "any", "6rem"), FIELD_HELP.pi_star),
        field("start_suggested", "Año de inicio sugerido: ", txt(m.start_suggested, "6rem", 6), FIELD_HELP.start_suggested),
        field("alpha_suggested", "α: ", num(m.alpha_suggested, "any", "6rem"), FIELD_HELP.alpha_suggested),
        field("kalman_phillips", "Kalman con curva de Phillips ", kp, FIELD_HELP.kalman_phillips),
        field("r_bar_source", "Tasa para r̄: ", rsel, FIELD_HELP.r_bar_source),
        field("r_bar_manual", "r̄ manual (%, si eliges «valor manual»): ",
          num(m.r_bar_manual != null ? +(100 * m.r_bar_manual).toFixed(3) : "", "0.1", "6rem")),
        field("default_dataset", "Serie por defecto: ", def)));
    // fuente y unidades de cada CSV (obligatorias)
    const fs = el("fieldset", {}, el("legend", {}, "Fuente y unidades de cada serie (obligatorias)"));
    form.headers = {};
    for (const [n, f] of Object.entries(draft.files)) {
      const fu = txt(f.header?.fuente, "22rem", 600), un = txt(f.header?.unidades, "22rem", 600);
      form.headers[n] = { fuente: fu, unidades: un };
      fs.append(el("div", { className: "wiz-field" }, el("b", {}, n),
        el("label", {}, "Fuente: ", fu), el("label", {}, "Unidades: ", un)));
    }
    const add = el("input", { type: "file", accept: ".csv,text/csv" });
    const addFl = flowsSelect();
    fs.append(el("div", { className: "wiz-field" }, el("label", {}, "Añadir otra serie (p. ej. la trimestral o la mensual): ", add),
      el("label", {}, " Flujos de una serie mensual: ", addFl)));
    add.addEventListener("change", async () => {
      if (!add.files.length) return;
      await saveValues(false);
      const files = [{ name: add.files[0].name, text: await add.files[0].text(), flows: addFl.value }];
      const r = await call("Subiendo…", () => api({ action: "upload", token: draft.token, files }));
      if (r) { keepMonthly(r, files); draft = r; render(); }
    });
    fs.append(el("div", { className: "wiz-field" },
      el("button", { type: "button", textContent: "Importar de un Excel o CSV de otra fuente…", disabled: busy,
        title: "Ficheros tal como los publican el INE, el banco central…: la aplicación propone las columnas y los fusiona por periodo (D-35)",
        on: { click: async () => {
          await saveValues(false);
          openImportData({ token: draft.token, name: draft.meta.name, onDone: (d) => { if (d) { draft = d; render(); } } });
        } } })));
    body.append(fs);
    const agg = aggregationBox();
    if (agg) body.append(agg);
    actions.append(btn("Cancelar", close), btn("Verificar →", async () => { if (await saveValues(true)) { step = 2; render(); } }, "primary"));
  }

  async function saveValues(report) {
    const v = (k) => form[k]?.value?.trim?.() ?? "";
    const n = (k) => (v(k) === "" ? null : Number(v(k)));
    const meta = {
      name: v("name") || draft.meta.iso3,
      currency: { code: v("code"), symbol: v("symbol"), units: v("units") || "moneda local" },
      S_nominal: n("S_nominal") ?? 1,
      regime: Object.fromEntries(Object.entries({ current: form.regime.value, since: v("since"), note: v("note") }).filter(([, x]) => x)),
      breaks: {},
      kalman_phillips: form.kalman_phillips.checked,
      default_dataset: form.default_dataset.value,
    };
    for (const k of Object.keys(form)) {
      if (k.startsWith("breaks_")) meta.breaks[k.slice(7)] = v(k).split(/[,;\s]+/).filter(Boolean).map((x) => x.toUpperCase());
    }
    if (n("base_year") !== null) meta.base_year = Math.round(n("base_year"));
    if (n("pi_star") !== null) meta.pi_star = n("pi_star") / 100;
    if (v("start_suggested")) meta.start_suggested = v("start_suggested");
    if (n("alpha_suggested") !== null) meta.alpha_suggested = n("alpha_suggested");
    // D-32: opción de r̄ (r_bar_manual solo con «valor manual»; null lo quita)
    meta.r_bar_source = form.r_bar_source.value;
    meta.r_bar_manual = null;
    if (meta.r_bar_source === "manual") {
      const rm = n("r_bar_manual");
      if (rm === null || !Number.isFinite(rm) || rm < -5 || rm > 20) {
        setStatus("Con «valor manual», escribe r̄ en % (entre −5 y 20).", "val-bad");
        return false;
      }
      meta.r_bar_manual = rm / 100;
    }
    const headers = {};
    for (const [f, h] of Object.entries(form.headers || {})) {
      headers[f] = { fuente: h.fuente.value.trim(), unidades: h.unidades.value.trim() };
    }
    const r = await call(report ? "Verificando…" : "Guardando los valores…", () => api({ action: "update", token: draft.token, meta, headers }));
    if (r) { draft = r; calibration = null; }
    return Boolean(r);
  }

  // ---------------------------------------------------------------- 3. verificación
  function renderReport() {
    body.append(reportView(draft.validation, calibration));
    if (calibration?.r_bar?.options) {
      const ch = rateChooser(calibration.r_bar, draft.meta.r_bar_source || "lending", draft.meta.r_bar_manual);
      body.append(el("fieldset", { className: "rate-fs" }, el("legend", {}, "Tasa para r̄ (D-32)"), ch.node,
        btn("Usar la opción marcada y recalibrar", async () => {
          let v;
          try { v = ch.value(); } catch (e) { setStatus(e.message, "val-bad"); return; }
          const r = await call("Recalibrando…", async () => {
            await api({ action: "update", token: draft.token, meta: v });
            return api({ action: "validate", token: draft.token, calibrate: true });
          });
          if (r) { draft = r; calibration = r.calibration || null; render(); }
        })));
    } else if (draft.validation?.ok) {
      body.append(el("p", { className: "hint" }, "La calibración de prueba muestra también qué r̄ daría cada tasa de interés (política, pasiva, activa, implícita) para elegir la más adecuada (D-32)."));
    }
    if (!draft.validation?.ok) {
      body.append(el("p", { className: "hint" }, "Vuelve a «Valores del modelo» para completar los datos que faltan, o cierra el asistente, corrige el CSV y súbelo de nuevo."));
    }
    actions.append(btn("Cancelar", close), btn("← Valores", () => { step = 1; render(); }),
      btn("Comprobar con una calibración de prueba (≈ 10 s)", async () => {
        const r = await call("Calibrando y verificando…", () => api({ action: "validate", token: draft.token, calibrate: true }));
        if (r) { draft = r; calibration = r.calibration || null; render(); }
      }, "", !draft.validation?.ok),
      btn("Siguiente →", () => { step = 3; render(); }, "primary", !draft.validation?.ok));
  }

  // ---------------------------------------------------------------- 4. países guardados
  function renderCurrent() {
    const L = cachedList() || { countries: [] };
    const others = L.countries.filter((c) => c.iso3 !== draft.meta.iso3);
    const same = L.countries.find((c) => c.iso3 === draft.meta.iso3);
    if (same) {
      const cb = el("input", { type: "checkbox", checked: confirmReplace, on: { change: () => { confirmReplace = cb.checked; render(); } } });
      body.append(el("p", { className: "warnbox" }, `Ya hay datos guardados de ${same.name} (${kb(same.bytes)}). `,
        el("label", {}, cb, " Sustituirlos por los nuevos (su calibración se regenerará si la pides en el paso siguiente).")));
    }
    if (!others.length) {
      body.append(el("p", {}, same ? "No hay otros países guardados." : "No hay ningún otro país guardado: este será el primero."));
    } else {
      body.append(el("p", {}, "¿Qué hacemos con los datos de los países que ya tienes? Puedes conservarlos para compararlos (cada uno ocupa poco) o borrarlos de verdad para no acumular datos."));
      const t = el("table", { className: "data compact" });
      t.innerHTML = "<thead><tr><th>País</th><th>Ocupa</th><th>Guardar</th><th>Borrar</th><th>Exportar antes de borrar</th></tr></thead>";
      const tb = el("tbody");
      for (const c of others) {
        decisions[c.iso3] ??= "keep";
        exportFirst[c.iso3] ??= true;
        const tr = el("tr");
        const radio = (v) => el("input", { type: "radio", name: `dec_${c.iso3}`, checked: decisions[c.iso3] === v,
          "aria-label": `${v === "keep" ? "Guardar" : "Borrar"} ${c.name}`, on: { change: () => { decisions[c.iso3] = v; render(); } } });
        const ex = el("input", { type: "checkbox", checked: exportFirst[c.iso3], disabled: decisions[c.iso3] !== "delete",
          "aria-label": `Exportar ${c.name} antes de borrarlo`, on: { change: () => { exportFirst[c.iso3] = ex.checked; } } });
        tr.append(el("td", {}, `${c.name} (${c.iso3})${c.iso3 === store.get().country ? " · actual" : ""}`), el("td", {}, kb(c.bytes)),
          el("td", {}, radio("keep")), el("td", {}, radio("delete")), el("td", {}, ex));
        tb.append(tr);
      }
      t.append(tb);
      body.append(el("div", { className: "table-scroll" }, t));
    }
    actions.append(btn("Cancelar", close), btn("← Verificación", () => { step = 2; render(); }),
      btn("Siguiente →", () => { step = 4; render(); }, "primary", Boolean(same) && !confirmReplace));
  }

  // ---------------------------------------------------------------- 5. guardar
  let result = null;
  function renderSave() {
    if (result) {
      body.append(el("p", { className: "val-ok" }, `✔ ${draft.meta.name} guardado.`));
      if (result.calibration) {
        body.append(el("p", {}, `Calibración: ${result.calibration.label} (preset «${result.calibration.id}»).`));
        if (result.calibration.warnings.length) body.append(el("ul", { className: "val-list warn" }, ...result.calibration.warnings.map((w) => el("li", {}, w))));
      }
      if (result.calibration_error) body.append(el("p", { className: "val-bad" }, `No se pudo calibrar: ${result.calibration_error}`));
      if (result.deletedNames.length) body.append(el("p", {}, `Borrados: ${result.deletedNames.join(", ")}.`));
      actions.append(btn("Cerrar y recargar", () => finish(), "primary"));
      return;
    }
    const del = Object.entries(decisions).filter(([, d]) => d === "delete").map(([k]) => k);
    const cal = el("input", { type: "checkbox", checked: doCalibrate, on: { change: () => { doCalibrate = cal.checked; } } });
    const use = el("input", { type: "checkbox", checked: useAfter, on: { change: () => { useAfter = use.checked; } } });
    body.append(
      el("label", {}, cal, " Generar la calibración del país para las secciones 1–4 (≈ 10 s). Sin ella, sus datos solo se usan en la sección 5."),
      el("label", {}, use, " Usar este país al terminar"),
      el("p", { className: "muted" }, `Se guardará ${draft.meta.name} (${draft.meta.iso3})` +
        (del.length ? ` y se borrarán de verdad: ${del.join(", ")}.` : ".") + " Después se recargará la página."));
    actions.append(btn("Cancelar", close), btn("← Países", () => { step = 3; render(); }), btn("Guardar", async () => {
      const L = cachedList() || { countries: [] };
      for (const iso of del) {
        if (!exportFirst[iso]) continue;
        const ok = await call(`Exportando ${iso}…`, () => exportCountry(iso));
        if (!ok) return;
      }
      const r = await call("Guardando" + (doCalibrate ? " y calibrando…" : "…"), () => api({ action: "save", token: draft.token,
        replace: confirmReplace, calibrate: doCalibrate, delete_current: del[0] ?? null }));
      if (!r) return;
      for (const iso of del.slice(1)) await call(`Borrando ${iso}…`, () => api({ action: "delete", iso3: iso }));
      result = { ...r, deletedNames: del.map((i) => L.countries.find((c) => c.iso3 === i)?.name || i), deleted: del };
      draft = { ...draft, saved: true };
      render();
    }, "primary"));
  }

  function finish() {
    const saved = draft.meta;
    const del = result.deleted || [];
    const presetId = result.calibration?.id;
    reloadWith(store, (st) => {
      if (del.includes(st.country)) st.country = null;
      if (useAfter) {
        const ds = `countries/${saved.iso3}/${saved.default_dataset}`;
        st.country = saved.iso3;
        st.potential.dataset = ds; st.potential.b_dataset = ds;
        st.potential.alpha = ""; st.potential.start = ""; st.potential.end = ""; st.potential.b_period = "";
        if (presetId) st.pendingPreset = presetId;      // se aplica al arrancar (main.js)
      }
      const curPreset = ctx.presets[st.presetId];
      if (curPreset?.country && del.includes(curPreset.country.iso3)) st.pendingPreset ??= "paper_open";
    }, `${saved.name} guardado.` + (del.length ? ` Borrados: ${result.deletedNames.join(", ")}.` : ""));
    draft = null;
  }

  render();
  dlg.showModal();
  loadList(true).catch(() => {});
}

// ------------------------------------------------------------------ gestionar países

export function openManager(store, ctx) {
  const dlg = el("dialog", { className: "report-dlg country-dlg" });
  const body = el("div");
  const status = el("p", { className: "wiz-status muted", "aria-live": "polite" });
  const actions = el("div", { className: "actions" });
  dlg.append(el("h2", {}, "Gestionar países"), body, status, actions);
  document.body.append(dlg);
  dlg.addEventListener("close", () => dlg.remove());
  let changed = false;
  let busy = false;

  async function call(label, fn) {
    if (busy) return null;
    busy = true; status.textContent = label; status.className = "wiz-status muted";
    try { const r = await fn(); status.textContent = ""; return r; } catch (e) { status.textContent = e.message; status.className = "wiz-status val-bad"; return null; } finally { busy = false; }
  }

  async function render() {
    let L;
    try { L = await loadList(true); } catch (e) { body.replaceChildren(el("p", { className: "val-bad" }, e.message)); return; }
    body.replaceChildren();
    if (!L.countries.length) {
      body.append(el("p", {}, "No hay ningún país guardado. La sección 5 solo dispone de los datos sintéticos de ejemplo y las secciones 1–4 de los presets del paper."));
    } else {
      const t = el("table", { className: "data compact countries-table" });
      t.innerHTML = "<thead><tr><th>País</th><th>Series</th><th>Datos de</th><th>Calibración</th><th>Ocupa</th><th>Acciones</th></tr></thead>";
      const tb = el("tbody");
      for (const c of L.countries) {
        const cur = c.iso3 === store.get().country;
        const acts = el("td", { className: "acts" },
          el("button", { type: "button", textContent: "Usar", disabled: cur, title: "Usar sus datos (y, si quieres, su calibración)",
            on: { click: () => { useCountry(store, ctx, c); dlg.close(); } } }),
          el("button", { type: "button", textContent: "Exportar", title: "Descargar una copia (zip) para guardarla o pasarla a otro ordenador",
            on: { click: () => call(`Exportando ${c.name}…`, () => exportCountry(c.iso3)) } }),
          el("button", { type: "button", textContent: "Importar datos…",
            title: "Añadir datos de un Excel o CSV de otra fuente (INE, banco central…) a sus series (D-35)",
            on: { click: () => openImportData({ iso3: c.iso3, name: c.name }) } }),
          el("button", { type: "button", textContent: c.has_calibration ? "Recalibrar…" : "Calibrar…",
            title: "Elige la tasa para r̄ y genera la calibración para las secciones 1–4 (≈ 10 s)",
            on: { click: () => openRate(c) } }),
          c.has_calibration ? el("button", { type: "button", textContent: "Quitar calibración",
            on: { click: async () => {
              if (!confirm(`¿Quitar la calibración de ${c.name}? Sus datos se conservan; desaparece su preset de las secciones 1–4.`)) return;
              if (await call("Quitando…", () => api({ action: "remove_calibration", iso3: c.iso3 }))) { changed = true; render(); }
            } } }) : null,
          el("button", { type: "button", textContent: "Borrar", className: "danger",
            on: { click: async () => {
              if (!confirm(`¿Borrar de verdad los datos de ${c.name} (${kb(c.bytes)}) y sus descargas?\n\nNo se puede deshacer. Si quieres conservar una copia, pulsa «Cancelar» y después «Exportar».`)) return;
              const r = await call(`Borrando ${c.name}…`, () => api({ action: "delete", iso3: c.iso3 }));
              if (r) { changed = true; status.textContent = `${c.name} borrado: se liberaron ${kb(r.freed_bytes)}.`; render(); }
            } } }));
        const tr = el("tr");
        tr.append(el("td", {}, `${c.name} (${c.iso3})${cur ? " · actual" : ""}`), el("td", {}, c.datasets.join(", ")),
          el("td", {}, c.downloaded || "—"), el("td", {}, c.has_calibration ? (c.preset_id ? `sí («${c.preset_id}»)` : "sí") : "no"),
          el("td", {}, kb(c.bytes)), acts);
        tb.append(tr);
      }
      t.append(tb);
      body.append(el("div", { className: "table-scroll" }, t));
    }
    const clear = el("button", { type: "button", textContent: "Vaciar la caché de descargas", disabled: !L.cache_bytes,
      title: "Borra las descargas guardadas y el extracto de la Penn World Table; se vuelven a descargar cuando hagan falta",
      on: { click: async () => {
        if (!confirm("¿Vaciar la caché de descargas? Los países guardados no se tocan.")) return;
        if (await call("Vaciando…", () => api({ action: "cache", clear: true }))) render();
      } } });
    body.append(el("p", { className: "muted" }, `Espacio usado: países ${kb(L.storage_bytes)} · caché de descargas ${kb(L.cache_bytes)} `, clear));
  }

  // D-32: elegir la tasa para r̄ y (re)calibrar
  const ratePanel = el("div");
  body.after(ratePanel);
  async function openRate(c) {
    const r = await call(`Comparando las tasas de ${c.name}…`, () => api({ action: "rate_options", iso3: c.iso3 }));
    if (!r) return;
    const ch = rateChooser(r.r_bar, r.current, r.manual);
    const go = el("button", { type: "button", className: "primary", textContent: c.has_calibration ? "Recalibrar" : "Calibrar",
      on: { click: async () => {
        let v;
        try { v = ch.value(); } catch (e) { status.textContent = e.message; status.className = "wiz-status val-bad"; return; }
        const req = { action: "calibrate", iso3: c.iso3 };
        if (v.r_bar_source !== r.current || v.r_bar_manual !== (r.manual ?? null)) Object.assign(req, v);
        const res = await call(`Calibrando ${c.name}…`, () => api(req));
        if (res) {
          changed = true; ratePanel.replaceChildren();
          status.textContent = `Calibración de ${c.name}: ${res.calibration.label}; r̄ = ${pct(res.calibration.r_bar?.value)}.` +
            (res.calibration.warnings.length ? ` Avisos: ${res.calibration.warnings.join(" · ")}` : "");
          render();
        }
      } } });
    ratePanel.replaceChildren(el("fieldset", { className: "rate-fs" },
      el("legend", {}, `Tasa para r̄ · ${c.name}`), ch.node,
      el("div", { className: "actions" }, el("button", { type: "button", textContent: "Cancelar", on: { click: () => ratePanel.replaceChildren() } }), go)));
    ratePanel.scrollIntoView?.({ block: "nearest" });
  }

  actions.append(
    el("button", { type: "button", textContent: "Importar un país…", on: { click: () => { dlg.close(); openWizard(store, ctx); } } }),
    el("button", { type: "button", textContent: "Cerrar", className: "primary", on: { click: () => dlg.close() } }));
  dlg.addEventListener("close", () => {
    if (!changed) return;
    reloadWith(store, (st) => {
      const L = cachedList() || { countries: [] };
      if (st.country && !L.countries.some((c) => c.iso3 === st.country)) st.country = null;
      const cp = ctx.presets[st.presetId];
      const live = new Set(L.countries.filter((c) => c.preset_id).map((c) => c.preset_id));
      if (cp?.country && !live.has(st.presetId)) st.pendingPreset = "paper_open";
    }, "Lista de países actualizada.");
  });
  render();
  dlg.showModal();
}
