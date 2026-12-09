// Importador general de datos (D-35, etapa 16.4): Excel (.xlsx, .xls) o CSV/TXT tal como los
// publican los institutos y bancos centrales → columnas de la aplicación → fusión por periodo en
// una serie de un país guardado o del borrador del asistente de importación.
// El fichero se queda en el navegador y se envía en cada paso (el servidor no lo guarda).
// Pasos: 1. Fichero · 2. Columnas · 3. Vista previa · 4. Verificación.
import { fmtNum } from "./format.js";
import { api, el, reloadWithMessage, reportView } from "./countries.js";

const STEPS = ["Fichero", "Columnas", "Vista previa", "Verificación"];
const CONF = { alta: "✔ alta", media: "≈ media", baja: "? baja" };
const MODE_HELP = {
  fill: "solo celdas vacías (lo existente no cambia)",
  replace: "lo importado sustituye a lo existente",
  splice: "reescala lo importado con el cociente del primer año común (la unión) y rellena los huecos",
  skip: "esta columna no se importa",
};

function fileToB64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).replace(/^data:[^,]*,/, ""));
    r.onerror = () => reject(new Error("No se pudo leer el fichero"));
    r.readAsDataURL(file);
  });
}

/**
 * Abre el importador.
 * target: { iso3, name } (país guardado: al terminar se guarda y se recarga la página) o
 *         { token, name, onDone(draft) } (borrador del asistente: vuelve a él con el borrador).
 */
export function openImportData(target) {
  const dlg = el("dialog", { className: "report-dlg country-dlg import-dlg" });
  const head = el("div", { className: "wiz-steps" });
  const body = el("div", { className: "wiz-body" });
  const status = el("p", { className: "wiz-status muted", "aria-live": "polite" });
  const actions = el("div", { className: "actions" });
  dlg.append(el("h2", {}, `Importar datos · ${target.name || target.iso3 || "borrador"}`), head, body, status, actions);
  document.body.append(dlg);

  let step = 0, busy = false;
  const S = { file: null, b64: null, filename: "", sheet: null, ins: null, rows: [], flows: "sum",
    fuente: "", unidades: "", dataset: null, newSeries: false, newName: "", pv: null, modes: {}, applied: null };

  const setStatus = (t, cls = "muted") => { status.textContent = t; status.className = `wiz-status ${cls}`; };
  async function call(label, fn) {
    if (busy) return null;
    busy = true; setStatus(label);
    try { const r = await fn(); setStatus(""); return r; } catch (e) { setStatus(e.message, "val-bad"); return null; } finally { busy = false; render(); }
  }
  const btn = (text, onClick, cls = "", disabled = false) =>
    el("button", { type: "button", textContent: text, className: cls, disabled: disabled || busy, on: { click: onClick } });
  const where = () => (target.token ? { token: target.token } : { iso3: target.iso3 });
  const fileReq = () => ({ file_b64: S.b64, filename: S.filename, ...(S.sheet ? { sheet: S.sheet } : {}) });
  const mapping = () => S.rows.map((r) => ({ index: r.index, target: r.target || null, scale: Number(r.scale) || 1, transform: r.transform || null }));
  const buildReq = () => ({ ...fileReq(), ...where(), mapping: mapping(), flows: S.flows,
    header: { fuente: S.fuente, unidades: S.unidades },
    ...(S.newSeries ? { new_series: true, dataset: S.newName } : (S.dataset ? { dataset: S.dataset } : {})) });

  function close() {
    if (S.applied && !target.token) api({ action: "discard", token: S.applied.token }).catch(() => {});
    dlg.close();
  }
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  dlg.addEventListener("close", () => dlg.remove());

  function render() {
    head.replaceChildren(...STEPS.map((s, i) => el("span", { className: i === step ? "on" : i < step ? "done" : "" }, `${i + 1}. ${s}`)));
    body.replaceChildren(); actions.replaceChildren();
    [renderFile, renderColumns, renderPreview, renderCheck][step]();
  }

  // ------------------------------------------------------------ 1. fichero
  async function inspect() {
    const r = await call("Leyendo el fichero…", () => api({ action: "import_inspect", ...fileReq() }));
    if (!r) return;
    S.ins = r;
    S.sheet = r.table.sheet;
    S.rows = (r.proposal?.columns || []).map((c) => ({ ...c, transform: c.transform || "" }));
    if (!S.unidades) {
      const u = r.table.title.find((t) => /^\(?\s*en\s/i.test(t));
      if (u) S.unidades = u.replace(/^\(|\)$/g, "").trim();
    }
    render();
  }
  function tableSummary(r) {
    const t = r.table, p = r.proposal?.periods;
    const box = el("div", { className: "import-summary" });
    if (t.title.length) box.append(el("p", {}, el("b", {}, "Título: "), t.title.join(" · ")));
    box.append(el("p", { className: "muted" },
      `Formato ${t.format}${t.sheet ? `, hoja «${t.sheet}»` : ""}${t.separator ? `, separador «${t.separator === "\t" ? "tabulador" : t.separator}», decimal «${t.decimal}»` : ""}` +
      `${t.orientation === "columns" ? ", periodos en columnas (traspuesta)" : ""}. ${t.columns.length} series, ${t.n_periods} filas de datos.`));
    if (p) {
      box.append(el("p", {}, el("b", {}, "Periodos: "),
        `${p.frequency}, ${p.first} – ${p.last} (${p.n})` +
        (p.nested ? `. Formato anidado: se descartan ${p.n_dropped} filas de año (totales anuales).` : "") +
        (p.daily ? ". Datos diarios: se promedian por mes." : "") +
        (p.descending ? ". Venían de más reciente a más antiguo." : "") +
        (Object.keys(p.marks).length ? ` Marcas de la fuente: «${Object.values(p.marks)[0]}» (preliminar o estimado).` : "") +
        (p.frequency === "mensual" ? " Se convertirán en trimestrales (D-33)." : "")));
    }
    if (r.period_error) box.append(el("p", { className: "val-bad" }, r.period_error));
    if (t.notes.length) box.append(el("p", { className: "muted" }, el("b", {}, "Notas: "), t.notes.join(" · ")));
    return box;
  }
  function renderFile() {
    const file = el("input", { type: "file", accept: ".csv,.txt,.xlsx,.xls,text/csv" });
    file.addEventListener("change", async () => {
      const f = file.files[0];
      if (!f) return;
      if (f.size > 8 * 1048576) { setStatus("El fichero supera 8 MiB.", "val-bad"); return; }
      S.file = f; S.filename = f.name; S.sheet = null; S.ins = null;
      S.b64 = await fileToB64(f);
      inspect();
    });
    const fu = el("input", { type: "text", value: S.fuente, maxLength: 300, style: "width:26rem", placeholder: "INE, cuadro 02.01.01 (enlace)",
      on: { input: () => { S.fuente = fu.value; } } });
    const un = el("input", { type: "text", value: S.unidades, maxLength: 300, style: "width:26rem", placeholder: "millones de Bs de 1990",
      on: { input: () => { S.unidades = un.value; } } });
    body.append(
      el("p", {}, "Sube un fichero tal como lo publica la fuente (INE, banco central…): Excel (.xlsx, .xls) o CSV/TXT, con sus títulos y notas. ",
        "La aplicación localiza la tabla, interpreta los periodos (años, trimestres, meses en español, fechas) y propone a qué columna del modelo corresponde cada serie. Nada se guarda sin tu confirmación."),
      el("div", { className: "wiz-field" }, el("label", {}, "Fichero: ", file),
        S.filename ? el("span", { className: "muted" }, ` ${S.filename}`) : null),
      el("div", { className: "wiz-field" }, el("label", {}, "Fuente (obligatoria): ", fu),
        el("div", { className: "hint" }, "Institución, cuadro y, si puedes, el enlace. Queda anotada en la serie junto a cada columna importada.")),
      el("div", { className: "wiz-field" }, el("label", {}, "Unidades: ", un),
        el("div", { className: "hint" }, "Obligatorias si los datos van a una serie nueva. Se propone la línea de unidades del título.")));
    if (S.ins) {
      if (S.ins.table.sheets.length > 1) {
        const sh = el("select", { on: { change: () => { S.sheet = sh.value; inspect(); } } });
        for (const n of S.ins.table.sheets) sh.append(new Option(n, n));
        sh.value = S.sheet;
        body.append(el("div", { className: "wiz-field" }, el("label", {}, "Hoja: ", sh)));
      }
      body.append(tableSummary(S.ins));
    }
    actions.append(btn("Cancelar", close), btn("Siguiente →", () => {
      if (!S.fuente.trim()) { setStatus("Escribe la fuente de los datos.", "val-bad"); return; }
      step = 1; render();
    }, "primary", !S.ins || !S.ins.proposal));
  }

  // ------------------------------------------------------------ 2. columnas
  function renderColumns() {
    const r = S.ins, targets = r.targets;
    body.append(tableSummary(r));
    const t = el("table", { className: "data compact import-map" });
    t.innerHTML = "<thead><tr><th>Serie de la fuente</th><th>Datos</th><th>Columna del modelo</th><th>Escala</th><th>Transformación</th><th>Propuesta</th></tr></thead>";
    const tb = el("tbody");
    const used = () => S.rows.filter((x) => x.target).map((x) => x.target);
    for (const row of S.rows) {
      const col = r.table.columns[row.index];
      const sel = el("select", { "aria-label": `Destino de ${row.name}` });
      sel.append(new Option("— ignorar —", ""));
      for (const [k, v] of Object.entries(targets)) sel.append(new Option(`${k} · ${v}`, k));
      sel.value = row.target || "";
      sel.addEventListener("change", () => { row.target = sel.value || null; render(); });
      const sc = el("input", { type: "number", step: "any", value: row.scale, style: "width:4.5rem", disabled: !row.target || !!row.transform,
        title: "Multiplica los valores (p. ej. 0,01 para pasar de % a fracción, 0,001 de miles a millones)",
        on: { change: () => { row.scale = Number(sc.value) || 1; } } });
      const tr = el("select", { disabled: !row.target });
      for (const [k, v] of Object.entries(r.transforms)) tr.append(new Option(v, k));
      tr.value = row.transform || "";
      tr.addEventListener("change", () => { row.transform = tr.value; render(); });
      const dup = row.target && used().filter((x) => x === row.target).length > 1;
      const note = el("td", { className: "wrap note" },
        el("span", { className: `conf conf-${row.confidence}` }, CONF[row.confidence] || ""), " ", row.reason,
        ...row.warnings.map((w) => el("div", { className: "hint warn-txt" }, `⚠ ${w}`)),
        dup ? el("div", { className: "val-bad" }, `${row.target} está elegida dos veces`) : null);
      const rowEl = el("tr", { className: row.target ? "on" : "" });
      rowEl.append(el("td", { className: "wrap" }, el("b", {}, row.name)),
        el("td", { className: "wrap muted" }, `${col.n} datos, ${col.first} – ${col.last}${col.sample.length ? `; p. ej. ${col.sample.slice(0, 2).map((v) => fmtNum(v, Math.abs(v) < 10 ? 3 : 1)).join("; ")}` : ""}${col.text_cells ? `; ${col.text_cells} celdas con texto` : ""}`),
        el("td", {}, sel), el("td", {}, sc), el("td", {}, tr), note);
      tb.append(rowEl);
    }
    t.append(tb);
    body.append(el("div", { className: "table-scroll" }, t));
    if (r.proposal.periods.frequency === "mensual") {
      const fl = el("select", { on: { change: () => { S.flows = fl.value; } } });
      fl.append(new Option("suma de los tres meses (flujos)", "sum"), new Option("media de los tres meses (índices)", "mean"));
      fl.value = S.flows;
      body.append(el("div", { className: "wiz-field" }, el("label", {}, "Flujos mensuales (Y, C, G, I, X, IM) a trimestre: ", fl)));
    }
    const n = S.rows.filter((x) => x.target).length;
    const dups = new Set(used()).size !== used().length;
    actions.append(btn("← Atrás", () => { step = 0; render(); }), btn("Cancelar", close),
      btn("Vista previa →", previewNow, "primary", !n || dups));
  }

  async function previewNow() {
    const r = await call("Preparando la vista previa…", () => api({ action: "import_preview", ...buildReq() }));
    if (!r) return;
    S.pv = r; S.dataset = r.dataset;
    if (r.new_series) { S.newSeries = true; S.newName = r.dataset; }
    for (const c of r.preview.columns) if (!(c.column in S.modes)) S.modes[c.column] = c.default_mode;
    step = 2; render();
  }

  // ------------------------------------------------------------ 3. vista previa
  function renderPreview() {
    const r = S.pv, b = r.build;
    body.append(el("p", {}, el("b", {}, "Serie construida: "),
      `${b.frequency}, ${b.first} – ${b.last} (${b.n} periodos). Columnas: ${Object.entries(b.columns).map(([k, v]) => `${k} ← «${v}»`).join("; ")}.` +
      (b.transforms.length ? ` Transformaciones: ${b.transforms.join("; ")}.` : "")));
    if (b.aggregation) body.append(el("ul", { className: "muted rules" }, ...b.aggregation.text.map((x) => el("li", {}, x))));
    // destino
    const same = r.datasets.filter((d) => d.frequency === b.frequency);
    const dsel = el("select");
    for (const d of same) dsel.append(new Option(`${d.name} (fusionar)`, d.name));
    dsel.append(new Option("serie nueva…", "__new__"));
    dsel.value = S.newSeries ? "__new__" : S.dataset;
    const nn = el("input", { type: "text", value: S.newName || `${b.frequency}_importada`, maxLength: 40, style: "width:14rem",
      pattern: "[a-z][a-z0-9_]*", title: "Minúsculas, cifras y _", disabled: dsel.value !== "__new__" });
    dsel.addEventListener("change", () => { nn.disabled = dsel.value !== "__new__"; });
    const apply = btn("Aplicar destino", async () => {
      S.newSeries = dsel.value === "__new__"; S.dataset = S.newSeries ? null : dsel.value; S.newName = nn.value.trim();
      S.modes = {};
      await previewNow();
    });
    body.append(el("fieldset", {}, el("legend", {}, "Destino"),
      el("div", { className: "wiz-field" }, el("label", {}, "Serie del país: ", dsel), " ", el("label", {}, "nombre: ", nn), " ", apply),
      el("div", { className: "hint" }, r.new_series ? `Se creará la serie «${r.dataset}» (necesita fuente y unidades).`
        : `Se fusiona por periodo en «${r.dataset}» (${r.preview.existing.first} – ${r.preview.existing.last}; columnas ${r.preview.existing.columns.join(", ")}).`)));
    const t = el("table", { className: "data compact import-map" });
    t.innerHTML = "<thead><tr><th>Columna</th><th>¿Existe?</th><th>Celdas nuevas</th><th>Comunes</th><th>Difieren</th><th>Existente / importado</th><th>Modo</th><th>Avisos</th></tr></thead>";
    const tb = el("tbody");
    for (const c of r.preview.columns) {
      const ms = el("select", { "aria-label": `Modo para ${c.column}`, title: MODE_HELP[S.modes[c.column]] || "" });
      for (const [k, v] of Object.entries(S.ins.modes)) {
        if (k === "splice" && !c.can_splice) continue;
        if (k === "replace" && !c.exists) continue;
        ms.append(new Option(v, k));
      }
      ms.value = S.modes[c.column] || "fill";
      ms.addEventListener("change", () => { S.modes[c.column] = ms.value; ms.title = MODE_HELP[ms.value]; });
      const tr = el("tr");
      tr.append(el("td", {}, el("b", {}, c.column)), el("td", {}, c.exists ? "sí" : "no (nueva)"),
        el("td", {}, String(c.n_new_cells)), el("td", {}, String(c.n_overlap)), el("td", {}, String(c.n_differ)),
        el("td", {}, c.ratio === null ? "—" : fmtNum(c.ratio, 4)), el("td", {}, ms),
        el("td", { className: "wrap" }, ...c.warnings.map((w) => el("div", { className: "hint warn-txt" }, `⚠ ${w}`)),
          c.new_periods ? el("div", { className: "muted" }, `Periodos nuevos: ${c.new_periods}`) : null,
          c.can_splice && c.splice ? el("div", { className: "muted" }, `Empalme en la unión: × ${fmtNum(c.splice.before, 6)} (${c.splice.periods_before})`
            + (Math.abs(c.splice.after / c.splice.before - 1) > 1e-9 ? `; al final × ${fmtNum(c.splice.after, 6)} (${c.splice.periods_after})` : "")) : null));
      tb.append(tr);
    }
    t.append(tb);
    body.append(el("div", { className: "table-scroll" }, t));
    for (const w of r.preview.warnings) body.append(el("p", { className: "hint warnbox" }, `⚠ ${w}`));
    body.append(el("details", {}, el("summary", {}, "Primeras líneas del CSV que se importará"), el("pre", { className: "csv-head" }, r.csv_head)));
    actions.append(btn("← Atrás", () => { step = 1; render(); }), btn("Cancelar", close),
      btn("Aplicar y verificar →", async () => {
        const res = await call("Aplicando y verificando…", () => api({ action: "import_apply", ...buildReq(), modes: S.modes }));
        if (!res) return;
        if (S.applied && !target.token && S.applied.token !== res.token) api({ action: "discard", token: S.applied.token }).catch(() => {});
        S.applied = res; step = 3; render();
      }, "primary"));
  }

  // ------------------------------------------------------------ 4. verificación
  function renderCheck() {
    const r = S.applied;
    const cells = Object.entries(r.merge.columns).filter(([, v]) => v.cells)
      .map(([k, v]) => `${k}: ${v.cells} celdas (${S.ins.modes[v.mode] || v.mode}${v.factor ? ` × ${fmtNum(v.factor, 4)}` : ""})`);
    body.append(el("p", {}, el("b", {}, `Serie «${r.dataset}»${r.new_series ? " (nueva)" : ""}: `), cells.join("; ") + "."),
      reportView(r.validation));
    if (target.token) {
      actions.append(btn("← Atrás", () => { step = 2; render(); }),
        btn("Volver al asistente", () => { const d = r.draft; dlg.close(); target.onDone?.(d); }, "primary"));
    } else {
      actions.append(btn("← Atrás", () => { step = 2; render(); }), btn("Cancelar", close),
        btn(`Guardar en ${target.name || target.iso3}`, async () => {
          if (!confirm(`¿Guardar los datos importados en ${target.name || target.iso3}? Se sustituye la serie «${r.dataset}» del paquete por la fusionada (lo existente se conserva salvo lo que elegiste reemplazar o empalmar). Conviene exportar antes una copia del país.`)) return;
          const s = await call("Guardando…", () => api({ action: "save", token: r.token, replace: true }));
          if (s) { S.applied = null; reloadWithMessage(`Datos importados en ${target.name || target.iso3} (serie «${r.dataset}»).`); }
        }, "primary", !r.validation.ok));
    }
  }

  render();
  dlg.showModal();
  return dlg;
}

