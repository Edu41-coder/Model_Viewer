// Parámetros, shocks y coeficientes compuestos. Réplica de engine/model/params.py.
// Todo en fracciones decimales (D-08). Los nombres coinciden con symbols.json.

export const PARAM_DEFAULTS = Object.freeze({
  Y_P: 1.0, c_lr: 0.65, psi: 0.18, gamma: 0.15, x: 0.0, im: 0.0,
  r_bar: 0.02, pi_star: 0.03, pi_ext_bar: null, tau: 0.15, tau_cyc: null,
  sigma_cyc: 0.7, phi_Ir: -0.6,
  eta_x: 0.0, eta_im: 0.0, im_cyc: 0.0, nu: 0.0,
  beta_pi: 1.5, beta_gap: 0.5, beta_efp: 1.0, eta: 0.7, theta: 0.0,
  phi_Cr: 0.0, phi_Icyc: 0.0, g_cyc: 0.0,
  spread_0: 0.0, spread_gap: 0.0, spread_policy: 0.0, spread_efp: 0.0, rho_smooth: 0.0,
});

export const PARAM_NAMES = Object.keys(PARAM_DEFAULTS);

export const EXTENSION_PARAMS = Object.freeze(["phi_Cr", "phi_Icyc", "g_cyc", "spread_0",
  "spread_gap", "spread_policy", "spread_efp", "rho_smooth"]);

export const SHOCK_NAMES = Object.freeze(["gp", "tp", "ss", "pie_gap", "r_disc", "efp",
  "r_ext_dev", "rp_dev", "ln_tt", "px_dev", "pim_dev", "pi_ext_gap", "dd_c", "dd_i", "ka", "fx_res"]);

/** Crea un objeto de parámetros completo. Rechaza nombres desconocidos. */
export function makeParams(values = {}) {
  const unknown = Object.keys(values).filter((k) => !(k in PARAM_DEFAULTS));
  if (unknown.length) throw new Error(`Parámetros desconocidos: ${unknown.sort().join(", ")}`);
  return Object.freeze({ ...PARAM_DEFAULTS, ...values });
}

/** Parámetros a partir de un preset JSON (ignora los de estado estacionario: A_N, L, …). */
export function paramsFromPreset(preset, overrides = {}) {
  const vals = {};
  for (const [k, e] of Object.entries(preset.params)) if (k in PARAM_DEFAULTS) vals[k] = e.value;
  return makeParams({ ...vals, ...overrides });
}

export function withParams(p, changes) {
  return makeParams({ ...p, ...changes });
}

export const tauC = (p) => (p.tau_cyc === null || p.tau_cyc === undefined ? p.tau : p.tau_cyc);
export const piExt = (p) => (p.pi_ext_bar === null || p.pi_ext_bar === undefined ? p.pi_star : p.pi_ext_bar);

/** Crea un objeto de shocks completo (los no indicados valen 0). */
export function makeShocks(values = {}) {
  const unknown = Object.keys(values).filter((k) => !SHOCK_NAMES.includes(k));
  if (unknown.length) throw new Error(`Shocks desconocidos: ${unknown.sort().join(", ")}`);
  const s = {};
  for (const n of SHOCK_NAMES) s[n] = Number(values[n] ?? 0);
  return Object.freeze(s);
}

/** efp = (r^EXT − r̄^EXT) + (rp − rp̄), más el valor directo (p. 19). */
export const efpTotal = (s) => s.efp + s.r_ext_dev + s.rp_dev;
/** ln TT = ln P^X − ln P^IM, más el valor directo (22–23). */
export const lnTTTotal = (s) => s.ln_tt + s.px_dev - s.pim_dev;

/** Coeficientes compuestos (mismo orden de claves que la dataclass Coeffs de Python). */
export function coeffs(p) {
  const mpc = 1.0 - p.sigma_cyc;
  const sigT = 1.0 - mpc * (1.0 - tauC(p));
  const etaNx = p.eta_x - p.eta_im;
  return {
    mpc,
    sig_tilde_cyc: sigT,
    k: sigT + p.im_cyc,                                   // D-15
    eta_nx: etaNx,
    eta_nx_t: p.eta_x * (1.0 - p.nu) + p.eta_im * p.nu,
    D: p.phi_Ir - etaNx,
    b_RRpi: p.beta_pi,
    b_RRgap: (p.beta_pi - 1.0) / p.eta + p.beta_gap,
    b_RRss: (p.beta_pi - 1.0) / p.eta,
    b_RRefp: (p.beta_pi - 1.0) * p.theta + p.beta_efp,
  };
}

export function usesExtensions(p, s) {
  return EXTENSION_PARAMS.some((n) => p[n] !== 0.0) || Boolean(s.dd_c || s.dd_i);
}

export function requireNoExtensions(p, s) {
  const active = EXTENSION_PARAMS.filter((n) => p[n] !== 0.0);
  if (s.dd_c || s.dd_i) active.push("dd_c/dd_i");
  if (s.ka) active.push("ka (cuenta de capital)");
  if (active.length) {
    throw new Error(`Extensiones del modelo ampliado (${active.join(", ")}) solo disponibles ` +
      "con tipo de cambio flexible (engine.model.expanded)");
  }
}

/** Aviso de restricción (D-09: se avisa sin bloquear). */
export function notice(code, message, value = null, ref = "", severity = "warning") {
  return { code, message, value, severity, ref };
}

/** Suma en orden de inserción (igual que sum(dict.values()) en Python). */
export function sumValues(obj) {
  let t = 0;
  for (const v of Object.values(obj)) t += v;
  return t;
}
