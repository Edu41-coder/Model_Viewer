// Intérprete mínimo de Markdown con fórmulas KaTeX (sin dependencias ni CDN).
// Admite: títulos (#–####), párrafos, listas con viñetas y numeradas (dos niveles), tablas,
// citas (>), regla (---), **negrita**, *cursiva*, `código`, [enlaces](url), $…$ y $$…$$.
// El texto se escapa siempre: el contenido es de confianza, pero así no puede inyectar HTML.
import { escapeHtml } from "./format.js";

function renderMath(tex, display) {
  try {
    return window.katex.renderToString(tex, { displayMode: display, throwOnError: false, strict: "ignore" });
  } catch {
    return `<code>${escapeHtml(tex)}</code>`;
  }
}

/** Extrae las fórmulas a marcadores para que el formato en línea no las toque. */
function protectMath(src, store) {
  return src
    .replace(/\$\$([\s\S]+?)\$\$/g, (_, t) => { store.push(renderMath(t.trim(), true)); return `\u0000M${store.length - 1}\u0000`; })
    .replace(/(^|[^\\$])\$([^\n$]+?)\$/g, (_, pre, t) => { store.push(renderMath(t, false)); return `${pre}\u0000M${store.length - 1}\u0000`; });
}

function inline(text) {
  let s = escapeHtml(text);
  const codes = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return `\u0001C${codes.length - 1}\u0001`; });
  s = s.replace(/\*\*(?=\S)([\s\S]+?)\*\*/g, "<strong>$1</strong>")     // la negrita puede contener *cursiva*
    .replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => {
      const safe = /^(https?:|\.{0,2}\/|#|[\w-]+\.(md|html|php))/i.test(u) ? u : "#";
      return `<a href="${safe}"${/^https?:/.test(safe) ? " target=\"_blank\" rel=\"noopener\"" : ""}>${t}</a>`;
    });
  return s.replace(/\u0001C(\d+)\u0001/g, (_, i) => `<code>${codes[+i]}</code>`);
}

function table(lines) {
  const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  const head = cells(lines[0]);
  const body = lines.slice(2).map(cells);
  const nw = head.map((h) => /^(D-xx|#|Nota)$/.test(h));   // short identifier columns: no line break
  return `<table class="data md"><thead><tr>${head.map((h, j) => `<th${nw[j] ? ' class="nw"' : ""}>${inline(h)}</th>`).join("")}</tr></thead><tbody>${
    body.map((r) => `<tr>${r.map((c, j) => `<td${nw[j] ? ' class="nw"' : ""}>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

function list(lines) {
  // dos niveles: los elementos con sangría ≥ 2 espacios cuelgan del anterior
  const ordered = /^\s*\d+\.\s/.test(lines[0]);
  const items = [];
  for (const l of lines) {
    const m = l.match(/^(\s*)(?:[-*]|\d+\.)\s+(.*)$/);
    if (!m) { if (items.length) items[items.length - 1].text += ` ${l.trim()}`; continue; }
    if (m[1].length >= 2 && items.length) items[items.length - 1].sub.push(l.replace(/^\s{2,4}/, ""));
    else items.push({ text: m[2], sub: [] });
  }
  const tag = ordered ? "ol" : "ul";
  return `<${tag}>${items.map((it) => `<li>${inline(it.text)}${it.sub.length ? list(it.sub) : ""}</li>`).join("")}</${tag}>`;
}

export function renderMarkdown(src) {
  const math = [];
  const text = protectMath(src.replace(/\r\n/g, "\n"), math);
  const lines = text.split("\n");
  const out = [];
  let i = 0;
  const isList = (l) => /^\s*(?:[-*]|\d+\.)\s+/.test(l);
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)$/))) {
      const n = Math.min(6, m[1].length + 2);          // en un panel, # se muestra como h3
      out.push(`<h${n}>${inline(m[2])}</h${n}>`); i++; continue;
    }
    if (/^---+\s*$/.test(l)) { out.push("<hr>"); i++; continue; }
    if (/^\|.*\|\s*$/.test(l) && i + 1 < lines.length && /^\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
      const block = [];
      while (i < lines.length && /^\|.*\|\s*$/.test(lines[i])) block.push(lines[i++]);
      out.push(table(block)); continue;
    }
    if (isList(l)) {
      const block = [];
      while (i < lines.length && lines[i].trim() && (isList(lines[i]) || /^\s{2,}/.test(lines[i]))) block.push(lines[i++]);
      out.push(list(block)); continue;
    }
    if (l.startsWith(">")) {
      const block = [];
      while (i < lines.length && lines[i].startsWith(">")) block.push(lines[i++].replace(/^>\s?/, ""));
      out.push(`<blockquote>${inline(block.join(" "))}</blockquote>`); continue;
    }
    const block = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|---+\s*$|\|)/.test(lines[i]) && !isList(lines[i])
      && !lines[i].startsWith(">")) block.push(lines[i++]);
    const para = block.join(" ");
    // una fórmula sola en su párrafo se muestra como bloque, sin <p>
    out.push(/^\u0000M\d+\u0000$/.test(para.trim()) ? para.trim() : `<p>${inline(para)}</p>`);
  }
  return out.join("\n").replace(/\u0000M(\d+)\u0000/g, (_, k) => math[+k]);
}
