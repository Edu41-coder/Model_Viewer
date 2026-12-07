// Explicaciones detalladas de cada gráfico (etapa 9): web/content/es/<sección>/<gráfico>.md,
// con respaldo en web/content/es/comun/<gráfico>.md para los gráficos comunes a varias secciones.
import { renderMarkdown } from "./markdown.js";

const cache = new Map();        // ruta → Promise<html | null>
const SAFE = /^[a-z_]+$/;
// rutas relativas al módulo (web/assets/js/ui/ → web/), válidas desde cualquier página
const BASE = new URL("../../../content/es/", import.meta.url);

function fetchMd(url) {
  const path = String(url);
  if (!cache.has(path)) {
    cache.set(path, fetch(path, { cache: "no-cache" })
      .then((r) => (r.ok ? r.text() : null))
      .catch(() => null));
  }
  return cache.get(path);
}

/** HTML de la explicación de un gráfico, o null si no existe. */
export async function loadExplanation(section, chart) {
  if (!SAFE.test(section) || !SAFE.test(chart)) return null;
  const md = (await fetchMd(new URL(`${section}/${chart}.md`, BASE))) ?? (await fetchMd(new URL(`comun/${chart}.md`, BASE)));
  return md === null ? null : renderMarkdown(md);
}

/** Desplegable «Explicación» de un panel. open/onToggle conservan su estado por panel. */
export function renderExplain(container, section, chart, open, onToggle) {
  container.replaceChildren();
  const det = document.createElement("details");
  det.className = "explain";
  det.open = open;
  det.innerHTML = `<summary>Explicación: ecuaciones, intuición y qué desplaza cada curva</summary>
    <div class="explain-body"><p class="muted">Cargando…</p></div>`;
  const body = det.querySelector(".explain-body");
  const fill = () => loadExplanation(section, chart).then((html) => {
    if (!det.isConnected) return;
    body.innerHTML = html ?? "<p class=\"muted\">Este gráfico todavía no tiene explicación.</p>";
  });
  if (open) fill();
  det.addEventListener("toggle", () => {
    if (det.open) fill();
    onToggle(det.open);
  });
  container.append(det);
}
