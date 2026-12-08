// Estado de la aplicación y persistencia en localStorage (CLAUDE.md, "Persistencia").
import { PARAM_DEFAULTS, SHOCK_NAMES } from "../engine/params.js";
import { ACCOUNTS_DEFAULTS } from "../engine/accounts.js";

export const STORAGE_KEY = "model_viewer.state.v1";
export const STATE_VERSION = 1;

/** Estilo fijo de cada escenario (paleta validada + tipo de línea como segunda codificación). */
export const SCENARIO_STYLES = [
  { color: "#191919", dash: "solid", label: "Base" },
  { color: "#257de0", dash: "dot", label: "Alt. 1" },
  { color: "#f47230", dash: "dash", label: "Alt. 2" },
  { color: "#00b894", dash: "dashdot", label: "Alt. 3" },
];

export const DEEP_OPEN = ["A_N", "A_X", "P_X", "L", "alpha", "tau", "r_bar", "delta", "c_lr", "L_N"];
export const DEEP_CLOSED = ["A", "rho_time", "tau", "L", "delta", "alpha"];

/** Unidades de los niveles: las del país (D-31, preset.country.units) o "unidades" (paper). */
const currencyOf = (preset) => preset?.country?.units || "unidades";

/** Valores del preset: parámetros del modelo, profundos (sección 3) y de las cuentas
 *  satélite (etapa 11, D-30: los que el preset no trae son los de Macronia). */
export function presetValues(preset) {
  const params = {};
  const deep = {};
  const accounts = { ...ACCOUNTS_DEFAULTS };
  for (const [k, e] of Object.entries(preset.accounts || {})) if (k in ACCOUNTS_DEFAULTS) accounts[k] = e.value;
  for (const [k, e] of Object.entries(preset.params)) {
    if (k in PARAM_DEFAULTS) params[k] = e.value;
    if (DEEP_OPEN.includes(k) || DEEP_CLOSED.includes(k)) deep[k] = e.value;
  }
  return { params, deep, accounts };
}

function scenariosFromPreset(preset) {
  const out = SCENARIO_STYLES.map((s, k) => ({
    name: s.label, enabled: k === 0, shocks: {},
  }));
  const ref = preset.reference?.[0];
  const list = ref ? (ref.scenarios || preset.reference) : [];
  list.slice(0, 4).forEach((sc, k) => {
    const shocks = {};
    for (const [n, v] of Object.entries(sc.shocks || {})) if (SHOCK_NAMES.includes(n)) shocks[n] = v;
    out[k] = { name: k === 0 ? "Base" : `Alt. ${k} — ${sc.id}`, enabled: true, shocks };
  });
  if (!list.length) {               // sin escenarios de referencia: un ejemplo de TT
    out[1] = { name: "Alt. 1 — caída de TT (−4 %)", enabled: true, shocks: { ln_tt: -0.04 } };
  }
  return out;
}

export function defaultState(presets, presetId = "paper_open") {
  const preset = presets[presetId];
  const { params, deep, accounts } = presetValues(preset);
  return {
    version: STATE_VERSION,
    presetId,
    params,
    deep,
    accounts,
    labor_mode: preset.labor_mode || "wage_equalization",
    country: preset.country?.iso3 ?? null,           // D-31: país activo (sección 5)
    scenarios: scenariosFromPreset(preset),
    activeScenario: 1,
    layout: 1,
    focusedPanel: 0,
    panels: [
      { section: "open", chart: "isrr", mode: preset.mode === "fixed" ? "fixed" : "flexible", units: {} },
      { section: "open", chart: "phillips", mode: "flexible", units: {} },
      { section: "open", chart: "nxq", mode: "flexible", units: {} },
      { section: "potential", chart: "c_levels", mode: "flexible", units: {} },
    ],
    units: { rates: "pct", flows: "pctYP", rer: "index", currency: currencyOf(presets[presetId]) },
    dynamic: { T: 16, shock: "ln_tt", kind: "ar1", size: -0.04, start: 1, persistence: 0.6,
               duration: 4, vars: ["gap", "pi", "r", "q"] },
    steady: { param: "A_N", out: "Y" },
    potential: {
      route: "C", dataset: "countries/BOL/anual", methods: ["hp", "loglinear", "production", "kalman"],
      hp_lambda: "", alpha: "", start: "", end: "", trend_breaks: "none", kalman_phillips: "auto",
      b_dataset: "countries/BOL/anual", b_period: "2024", b_mode: "flexible", observed: {},
      a_param: "L",
    },
  };
}

/** Une un estado guardado con el de referencia: ignora claves desconocidas o inválidas. */
export function sanitize(saved, presets) {
  if (!saved || typeof saved !== "object" || saved.version !== STATE_VERSION) return null;
  if (!presets[saved.presetId]) return null;
  const base = defaultState(presets, saved.presetId);
  const out = { ...base };
  for (const k of ["layout", "focusedPanel", "activeScenario", "labor_mode"]) {
    if (k in saved) out[k] = saved[k];
  }
  out.layout = [1, 2, 3, 4].includes(saved.layout) ? saved.layout : 1;
  out.params = { ...base.params };
  for (const [k, v] of Object.entries(saved.params || {})) {
    if (k in PARAM_DEFAULTS && (typeof v === "number" || v === null)) out.params[k] = v;
  }
  out.deep = { ...base.deep };
  for (const [k, v] of Object.entries(saved.deep || {})) if (typeof v === "number") out.deep[k] = v;
  out.accounts = { ...base.accounts };
  for (const [k, v] of Object.entries(saved.accounts || {})) {
    if (k in ACCOUNTS_DEFAULTS && typeof v === "number" && Number.isFinite(v)) out.accounts[k] = v;
  }
  if (Array.isArray(saved.scenarios) && saved.scenarios.length === 4) {
    out.scenarios = saved.scenarios.map((s, i) => ({
      name: String(s.name ?? base.scenarios[i].name).slice(0, 60),
      enabled: i === 0 ? true : Boolean(s.enabled),
      shocks: Object.fromEntries(Object.entries(s.shocks || {})
        .filter(([n, v]) => SHOCK_NAMES.includes(n) && typeof v === "number")),
    }));
  }
  if (Array.isArray(saved.panels) && saved.panels.length === 4) {
    out.panels = saved.panels.map((p, i) => ({ ...base.panels[i], ...p, units: { ...(p.units || {}) } }));
  }
  for (const k of ["units", "dynamic", "steady", "potential"]) {
    out[k] = { ...base[k], ...(saved[k] || {}) };
  }
  // D-31: los conjuntos "bolivia/bolivia_<x>" pasaron a ser "countries/BOL/<x>"
  for (const k of ["dataset", "b_dataset"]) {
    const m = /^bolivia\/bolivia_([a-z_]+)$/.exec(String(out.potential[k]));
    if (m) out.potential[k] = `countries/BOL/${m[1]}`;
  }
  out.activeScenario = Math.min(3, Math.max(0, Number(saved.activeScenario) || 0));
  // D-31: país activo y preset pendiente de aplicar tras recargar
  if (typeof saved.country === "string" && /^[A-Z]{3}$/.test(saved.country)) out.country = saved.country;
  else if (saved.country === null) out.country = null;
  if (typeof saved.pendingPreset === "string" && /^[a-z][a-z0-9_]{0,63}$/.test(saved.pendingPreset)) out.pendingPreset = saved.pendingPreset;
  out.focusedPanel = Math.min(3, Math.max(0, Number(saved.focusedPanel) || 0));
  return out;
}

export function createStore(initial) {
  let state = initial;
  const subs = new Set();
  let saveTimer = null;
  let frozen = false;   // tras saveForReload: la página está a punto de recargarse
  return {
    get: () => state,
    /** update(fn, meta): fn recibe una copia y la modifica o devuelve otra. meta.soft = true
     *  indica un cambio de valor desde un control (no hay que reconstruir la barra lateral). */
    update(fn, meta = {}) {
      const draft = structuredClone(state);
      const res = fn(draft);
      state = res || draft;
      subs.forEach((f) => f(state, meta));
      clearTimeout(saveTimer);
      if (frozen) return;
      saveTimer = setTimeout(() => {
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch { /* lleno o bloqueado */ }
      }, 300);
    },
    replace(next) { state = next; subs.forEach((f) => f(state, {})); if (!frozen) localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); },
    /** D-31: guarda el estado con el que arrancará la página tras recargar, sin dibujarlo aquí
     *  (puede citar un preset que esta página aún no conoce) y sin que un guardado posterior lo pise. */
    saveForReload(next) {
      clearTimeout(saveTimer);
      frozen = true;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    },
    subscribe(f) { subs.add(f); return () => subs.delete(f); },
  };
}
