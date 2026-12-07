// Exportaciones (etapa 10): CSV en el cliente; Excel y PDF con Python (web/api/export_xlsx.php,
// web/api/report_pdf.php); PNG con Plotly.downloadImage. Los datos de cada gráfico se leen de lo
// que realmente se dibuja: las trazas de Plotly (en las unidades del gráfico) y las tablas HTML.
import { flatten } from "../engine/model.js";
import { effectiveUnits, UNIT_OPTIONS } from "./format.js";
import { solveScenarios } from "./plot.js";

const API = new URL("../../../api/", import.meta.url);

const strip = (s) => String(s ?? "").replace(/<br\s*\/?>/gi, " ").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();

function axisTitle(gd, axId, letter) {
  const key = `${letter}axis${axId && axId !== letter ? axId.slice(1) : ""}`;
  const ax = gd._fullLayout?.[key];
  return { title: strip(ax?.title?.text ?? ""), type: ax?.type };
}

const arr = (v) => (v == null ? null : Array.from(v, (x) => (x === undefined ? null : x)));

/** Series de un gráfico Plotly: nombre, x, y (z en mapas de calor) y títulos de los ejes. */
function plotSeries(gd) {
  if (!gd?.data?.length || !gd._fullLayout) return [];
  return gd.data.map((t, k) => {
    const xa = axisTitle(gd, t.xaxis || "x", "x");
    const ya = axisTitle(gd, t.yaxis || "y", "y");
    let x = t.x;
    if (xa.type === "multicategory" && Array.isArray(x) && x.length === 2 && Array.isArray(x[0])) {
      x = x[0].map((a, i) => `${a} · ${x[1][i]}`);
    }
    const s = {
      name: strip(t.name) || (t.type === "heatmap" || t.type === "contour" ? "mapa" : `serie ${k + 1}`),
      type: t.type || "scatter", xlabel: xa.title, ylabel: ya.title,
      x: arr(x), y: arr(t.y), hidden: t.visible === "legendonly" || t.visible === false,
    };
    if (t.z) s.z = Array.from(t.z, (row) => arr(row));
    if (t.orientation === "h") { s.xlabel = ya.title; s.ylabel = xa.title; [s.x, s.y] = [s.y, s.x]; }
    return s;
  }).filter((s) => s.x || s.y || s.z);
}

/** Número en formato español («1.262.211,802», «−0,25») o null si la celda no es solo un número. */
function parseEs(text) {
  const t = text.replace(/[\s  ]/g, "").replace(/−/g, "-");
  if (!/^-?\d{1,3}(\.\d{3})*(,\d+)?$|^-?\d+(,\d+)?$/.test(t)) return null;
  return Number(t.replace(/\./g, "").replace(",", "."));
}

/** Tablas HTML dentro del gráfico (tablas de resultados, vía C, restricciones…), sin botones. */
function htmlTables(el) {
  return [...el.querySelectorAll("table")].map((tb) => {
    const cellText = (c) => {
      const cl = c.cloneNode(true);
      cl.querySelectorAll("button, input, select, .katex-mathml").forEach((b) => b.remove());
      return strip(cl.textContent);
    };
    const headRow = tb.tHead?.rows[0] || null;
    const columns = headRow ? [...headRow.cells].map(cellText) : [];
    const bodyRows = [...(tb.tBodies[0]?.rows || tb.rows)].filter((r) => r !== headRow);
    let rows = bodyRows.map((r) => [...r.cells].map((c) => {
      const t = cellText(c);
      const n = parseEs(t);
      return n === null ? t : n;
    }));
    // columnas vacías (las de los botones «Usar») fuera
    const width = Math.max(columns.length, ...rows.map((r) => r.length));
    const keep = [...Array(width).keys()].filter((j) => (columns[j] ?? "") !== "" || rows.some((r) => r[j] !== "" && r[j] != null));
    rows = rows.map((r) => keep.map((j) => r[j] ?? null));
    const cap = tb.caption ? strip(tb.caption.textContent) : "";
    return { title: cap, columns: keep.map((j) => columns[j] ?? ""), rows };
  });
}

export function chartData(el) {
  const gd = el.data ? el : null;
  return {
    title: strip(gd?._fullLayout?.title?.text ?? ""),
    series: plotSeries(gd),
    tables: htmlTables(el),
    isPlot: Boolean(gd?._fullLayout),
  };
}

export function unitsNote(state, panel) {
  const u = effectiveUnits(state.units, panel.units);
  const lab = (k) => (UNIT_OPTIONS[k].find(([v]) => v === u[k]) || [u[k], u[k]])[1];
  return `Unidades del gráfico: tasas en ${lab("rates")}; flujos en ${u.flows === "money" ? u.currency : lab("flows")}; ` +
    `tipo de cambio real como ${lab("rer")}.`;
}

// ------------------------------------------------------------------ CSV (en el cliente)

function sharedX(series) {
  if (!series.length || series.some((s) => !s.x || s.z)) return null;
  const x = series[0].x;
  return series.every((s) => s.x.length === x.length && s.x.every((v, i) => v === x[i])) ? x : null;
}

/** CSV con cabecera de metadatos (#). flavor "es": «;» y coma decimal (Excel en español). */
export function toCsv(desc, data, flavor = "es") {
  const sep = flavor === "es" ? ";" : ",";
  const num = (v) => (typeof v === "number" ? (flavor === "es" ? String(v).replace(".", ",") : String(v)) : v);
  const q = (v) => {
    if (v === null || v === undefined) return "";
    const s = String(num(v));
    return /[";,\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const line = (cells) => cells.map(q).join(sep);
  const out = [
    `# Model_Viewer · Tanner (2017), IMF WP/17/123`,
    `# Panel ${desc.panel + 1}: ${desc.section_label} · ${desc.chart_label}${data.title ? ` — ${data.title}` : ""}`,
    `# Preset: ${desc.preset_label} · escenarios: ${desc.scenarios} · generado: ${new Date().toLocaleString("es-ES")}`,
    `# ${desc.units_note}`,
  ];
  if (desc.banner) out.push(`# AVISO: ${desc.banner}`);
  const x = sharedX(data.series);
  if (x) {
    const ys = new Set(data.series.map((s) => s.ylabel));
    if (ys.size === 1 && data.series[0].ylabel) out.push(`# Eje vertical: ${data.series[0].ylabel}`);
    out.push(line([data.series[0].xlabel || "x", ...data.series.map((s) => s.name + (s.hidden ? " (oculta)" : "")
      + (ys.size > 1 && s.ylabel ? ` — ${s.ylabel}` : ""))]));
    x.forEach((xv, i) => out.push(line([xv, ...data.series.map((s) => s.y?.[i] ?? null)])));
  } else if (data.series.length) {
    const hasZ = data.series.some((s) => s.z);
    out.push(line(["serie", "eje_x", "eje_y", "x", "y", ...(hasZ ? ["z"] : []), "oculta"]));
    for (const s of data.series) {
      if (s.z) {
        s.z.forEach((row, i) => row.forEach((zv, j) => out.push(line([s.name, s.xlabel, s.ylabel, s.x?.[j] ?? j, s.y?.[i] ?? i, zv, s.hidden ? "sí" : ""]))));
        continue;
      }
      const n = Math.max(s.x?.length || 0, s.y?.length || 0);
      for (let i = 0; i < n; i++) {
        out.push(line([s.name, s.xlabel, s.ylabel, s.x?.[i] ?? null, s.y?.[i] ?? null, ...(hasZ ? [null] : []), s.hidden ? "sí" : ""]));
      }
    }
  }
  for (const t of data.tables) {
    out.push("");
    if (t.title) out.push(`# Tabla: ${t.title}`);
    if (t.columns.length) out.push(line(t.columns));
    t.rows.forEach((r) => out.push(line(r)));
  }
  return `﻿${out.join("\r\n")}\r\n`;
}

// ------------------------------------------------------------------ descargas

export function fileStem(desc) {
  const clean = (s) => String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "");
  const d = new Date();
  const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
  return `model_viewer_${clean(desc.preset_id)}_${clean(desc.chart_label).slice(0, 40)}_${stamp}`;
}

export function downloadBlob(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/** Imagen PNG de un gráfico para el PDF (ancho fijo; alto proporcional al panel). */
export async function chartPng(el) {
  if (!el.data || !el._fullLayout) return null;
  const w = 880;                 // a 174 mm de ancho, el texto del gráfico queda a ≈ 8 pt
  const ratio = el.clientHeight && el.clientWidth ? el.clientHeight / el.clientWidth : 0.6;
  const h = Math.round(Math.min(1500, Math.max(480, w * ratio)));
  return window.Plotly.toImage(el, { format: "png", width: w, height: h, scale: 2 });
}

export function downloadPng(el, desc) {
  if (!el.data || !el._fullLayout) return false;
  window.Plotly.downloadImage(el, { format: "png", scale: 2, width: Math.max(700, el.clientWidth),
    height: Math.max(420, el.clientHeight), filename: fileStem(desc) });
  return true;
}

/** Petición común a Excel y PDF. descs: descriptores de panel (panels.js → describePanel). */
export async function buildRequest(state, ctx, descs, kind, options = {}, withImages = false) {
  const preset = ctx.presets[state.presetId];
  const modes = [...new Set(descs.map((d) => (d.section === "closed" ? "closed" : d.section === "open" ? d.mode : null)).filter(Boolean))];
  if (kind === "report" && !modes.length) modes.push(preset.mode === "closed" ? "closed" : preset.mode || "flexible");
  const js_results = [];
  for (const m of modes) {
    for (const sc of solveScenarios(state, m).list) {
      if (sc.res) {
        const { notices, ...flat } = flatten(sc.res);
        js_results.push({ mode: m, k: sc.k, flat });
      }
    }
  }
  const charts = [];
  for (const d of descs) {
    const data = chartData(d.chartEl);
    charts.push({
      panel: d.panel, section: d.section, chart: d.chart, mode: d.mode,
      section_label: d.section_label, chart_label: d.chart_label, title: data.title,
      units_note: d.units_note, banner: d.banner, notices: d.notices,
      series: data.series, tables: data.tables,
      image_png: withImages ? await chartPng(d.chartEl) : null,
    });
  }
  const lab = (k) => (UNIT_OPTIONS[k].find(([v]) => v === state.units[k]) || [0, state.units[k]])[1];
  return {
    kind, preset_id: state.presetId, params: state.params, deep: state.deep,
    scenarios: state.scenarios, result_modes: kind === "chart_pdf" ? [] : modes, js_results,
    units: { rates: lab("rates"), flows: lab("flows"), rer: lab("rer"), currency: state.units.currency },
    options, charts,
  };
}

/** POST a Python; descarga el fichero o lanza un Error con el mensaje del servidor. */
export async function postExport(endpoint, payload) {
  const r = await fetch(new URL(endpoint, API), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  const type = r.headers.get("Content-Type") || "";
  if (!r.ok || type.includes("application/json")) {
    let msg = `error HTTP ${r.status}`;
    try { msg = (await r.json()).error || msg; } catch { /* sin cuerpo JSON */ }
    throw new Error(msg);
  }
  const name = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "model_viewer";
  downloadBlob(await r.blob(), name);
  return name;
}
