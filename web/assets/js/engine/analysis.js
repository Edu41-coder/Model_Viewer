// Curvas para los gráficos, barridos, multiplicadores y mapa EML.
// Réplica de engine/model/analysis.py. Todo en fracciones decimales (D-08).
import {
  PARAM_NAMES, SHOCK_NAMES, coeffs, efpTotal, lnTTTotal, makeShocks, piExt, usesExtensions,
  withParams,
} from "./params.js";
import { expandedCoeffs, rrCoeffs, solve, steadyStateNominalRate } from "./model.js";

export function linspace(a, b, n) {
  const out = [];
  for (let k = 0; k < n; k++) out.push(a + (b - a) * k / (n - 1));
  return out;
}

const asShocks = (s) => makeShocks(s || {});

/** Tasa real r en función del gap para la IS y la RR (o la paridad, en modo fijo).
 *  closed: IS (12), RR (13). flexible: IS (28), RR (27) o formas ampliadas. */
export function isRrCurves(p, s, mode, gaps, iPrev = null) {
  s = asShocks(s);
  const c = coeffs(p);
  const efp = efpTotal(s), tt = lnTTTotal(s);
  const fp = s.gp - c.mpc * s.tp;
  if (mode === "closed") {
    const IS = gaps.map((g) => p.r_bar + (g * c.sig_tilde_cyc - fp) / p.phi_Ir);
    const RR = gaps.map((g) => p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * g - c.b_RRss * s.ss + s.r_disc);
    return { gap: gaps, IS, RR, labels: ["IS", "RR"] };
  }
  if (mode === "fixed") {
    const qOf = (g) => -(g - s.ss) / p.eta - p.theta * efp;
    const IS = gaps.map((g) => p.r_bar + (c.k * g - fp - c.eta_nx * qOf(g) - c.eta_nx_t * tt) / p.phi_Ir);
    const RR = gaps.map((g) => p.r_bar + (1 - p.theta) * efp - (g - s.ss) / p.eta);
    return { gap: gaps, IS, RR, labels: ["IS", "Paridad (tipo fijo)"] };
  }
  if (mode !== "flexible") throw new Error(mode);
  if (!usesExtensions(p, s)) {
    const IS = gaps.map((g) => p.r_bar + (c.k * g - (fp + c.eta_nx * efp + c.eta_nx_t * tt)) / c.D);
    const RR = gaps.map((g) => p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * g - c.b_RRss * s.ss
      + c.b_RRefp * efp + s.r_disc);
    return { gap: gaps, IS, RR, labels: ["IS", "RR"] };
  }
  const rr = rrCoeffs(p, c);
  const e = expandedCoeffs(p, c, rr);
  const dd = fp + s.dd_c + s.dd_i;
  const pi_e = p.pi_star + s.pie_gap;
  const ip = iPrev === null || iPrev === undefined ? steadyStateNominalRate(p) : iPrev;
  const smooth = p.rho_smooth * (ip - pi_e - p.r_bar);
  const IS = gaps.map((g) => p.r_bar + ((e.J98 * g - e.J106 * efp - c.eta_nx_t * tt - dd) / e.J101
    - p.spread_gap * g - p.spread_efp * efp) / e.one_sp);
  const RR = gaps.map((g) => p.r_bar + rr.b_pi * s.pie_gap + rr.b_gap * g - rr.b_ss * s.ss
    + rr.b_efp * efp + s.r_disc + smooth);
  return { gap: gaps, IS, RR, labels: ["IS", "RR"] };
}

/** Inflación en función del gap: (11) cerrada, (26) abierta; anclada en π^EXT si es fijo. */
export function phillipsCurve(p, s, mode, gaps) {
  s = asShocks(s);
  const anchor = mode === "fixed" ? piExt(p) + s.pi_ext_gap : p.pi_star + s.pie_gap;
  const shift = mode === "closed" ? 0.0 : p.theta * efpTotal(s);
  return { gap: gaps, pi: gaps.map((g) => anchor + (g - s.ss) / p.eta + shift) };
}

/** Regla de Taylor (25): tasa nominal en función de la inflación, dado el gap. */
export function taylorCurve(p, s, gap, pis) {
  s = asShocks(s);
  const pi_e = p.pi_star + s.pie_gap;
  const i = pis.map((x) => p.r_bar + pi_e + p.beta_pi * (x - p.pi_star) + p.beta_gap * gap
    + p.beta_efp * efpTotal(s) + s.r_disc);
  return { pi: pis, i };
}

/** Ec. (30): nx/Y^P frente al tipo de cambio real, dados el gap y ln TT (Fig. 5). */
export function nxQLine(p, s, gap, qs) {
  s = asShocks(s);
  const c = coeffs(p);
  const tt = lnTTTotal(s);
  return {
    q: qs,
    q_index: qs.map((q) => 100 * (1 + q)),
    nx_ratio: qs.map((q) => p.x - p.im + c.eta_nx * q + c.eta_nx_t * tt - p.im_cyc * gap),
  };
}

/** Estática comparativa: resuelve para cada valor de un parámetro o de un shock. */
export function sweep(p, s, mode, name, values, outputs = ["gap", "pi", "r", "i"]) {
  s = asShocks(s);
  const res = Object.fromEntries(outputs.map((k) => [k, []]));
  for (const v of values) {
    let r;
    if (PARAM_NAMES.includes(name)) r = solve(withParams(p, { [name]: v }), s, mode);
    else if (SHOCK_NAMES.includes(name)) r = solve(p, { ...s, [name]: v }, mode);
    else throw new Error(`'${name}' no es un parámetro ni un shock`);
    for (const k of outputs) res[k].push(k in r ? r[k] : NaN);
  }
  return { name, values, ...res };
}

export const MULTIPLIER_SHOCKS = Object.freeze({
  closed: ["gp", "tp", "ss", "pie_gap", "r_disc"],
  flexible: ["gp", "tp", "ss", "pie_gap", "r_disc", "efp", "ln_tt", "dd_c", "dd_i"],
  fixed: ["gp", "tp", "ss", "efp", "ln_tt", "pi_ext_gap"],
});

/** Efecto de una unidad de cada shock sobre cada variable (el modelo es lineal). */
export function multipliers(p, mode, outputs = ["gap", "pi", "r", "i", "q", "nx_ratio"]) {
  const base = solve(p, {}, mode);
  const out = {};
  for (const sh of MULTIPLIER_SHOCKS[mode]) {
    const r = solve(p, { [sh]: 1.0 }, mode);
    out[sh] = {};
    for (const k of outputs) if (k in r) out[sh][k] = r[k] - base[k];
  }
  return out;
}

/** Condición EML (D-10) sobre una rejilla (η_nx, im_cyc); η_x = η_im + η_nx. */
export function emlMap(p, etaNxValues, imCycValues) {
  const z = imCycValues.map((imc) => etaNxValues.map((enx) =>
    solve(withParams(p, { eta_x: p.eta_im + enx, im_cyc: imc }), {}, "flexible").coeffs.eml));
  return { eta_nx: etaNxValues, im_cyc: imCycValues, eml: z };
}
