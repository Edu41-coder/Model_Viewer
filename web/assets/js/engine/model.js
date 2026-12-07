// Solucionadores de equilibrio: cerrada (ec. 6b–14), abierta flexible (15–35), fija (D-06)
// y ampliada / Macronia con suavizado (A4–A6, D-13, D-16, D-19, D-20).
// Réplica de engine/model/{closed,open_economy,expanded,solver}.py: mismo orden de
// operaciones para que la paridad con Python sea exacta (docs/model_spec.md §1–§5).
import { closedChecks, emlValue, fixedChecks, openChecks, openChecksExpanded } from "./checks.js";
import {
  coeffs, efpTotal, lnTTTotal, makeShocks, notice, piExt, requireNoExtensions, sumValues, tauC,
  usesExtensions,
} from "./params.js";

// --------------------------------------------------------------------------- cerrada

export function solveClosed(p, s) {
  requireNoExtensions(p, s);
  const c = coeffs(p);
  const fp = s.gp - c.mpc * s.tp;                              // impulso fiscal
  const den = c.sig_tilde_cyc / p.phi_Ir - c.b_RRgap;          // denominador de (14)

  const comp = {                                               // Fig. 1, componentes (a)–(d)
    expectations: c.b_RRpi * s.pie_gap / den,
    supply: -c.b_RRss * s.ss / den,
    fiscal: (fp / p.phi_Ir) / den,
    monetary: s.r_disc / den,
  };
  const gap = sumValues(comp);                                 // (14)

  const pi_e = p.pi_star + s.pie_gap;
  const pi = pi_e + (gap - s.ss) / p.eta;                      // (11)
  const r = p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * gap - c.b_RRss * s.ss + s.r_disc; // (13)
  const i = r + pi;

  const demand = {                                             // Fig. 2, % de Y^P
    C: c.mpc * ((1 - tauC(p)) * gap - s.tp),
    I: p.phi_Ir * (r - p.r_bar),
    G: s.gp,
  };
  return {
    mode: "closed",
    gap, pi, pi_e, r, i,
    Y: p.Y_P * (1 + gap),
    C: p.Y_P * (p.c_lr + demand.C),                            // (6b)
    I: p.Y_P * (p.psi + demand.I),                             // (7)
    G: p.Y_P * (p.gamma + demand.G),                           // (3)
    components: comp,
    demand,
    coeffs: { den, fp, ...c },
    notices: closedChecks(p, c, den),
  };
}

// --------------------------------------------------------------------------- abierta

function externalBlock(p, c, s, gap, r, q, efp, lnTT) {
  const rpx = q + (1 - p.nu) * lnTT;                           // (22')
  const rpim = q - p.nu * lnTT;                                // (23')
  const demand = {                                             // Fig. 6, % de Y^P
    C: c.mpc * ((1 - tauC(p)) * gap - s.tp),
    I: p.phi_Ir * (r - p.r_bar),
    G: s.gp,
    X: p.eta_x * rpx,                                          // (16)
    IM: p.im_cyc * gap + p.eta_im * rpim,                      // (18), D-03
  };
  demand.NX = demand.X - demand.IM;
  const levels = {
    Y: p.Y_P * (1 + gap),
    C: p.Y_P * (p.c_lr + demand.C),
    I: p.Y_P * (p.psi + demand.I),
    G: p.Y_P * (p.gamma + demand.G),
    X: p.Y_P * (p.x + demand.X),
    IM: p.Y_P * (p.im + demand.IM),
  };
  levels.NX = levels.X - levels.IM;
  const nx_ratio = p.x - p.im + c.eta_nx * q + c.eta_nx_t * lnTT - p.im_cyc * gap;   // (30)
  return {
    q, q_index: 100.0 * (1.0 + q), rpx, rpim,
    nx_ratio, nx_baseline: p.x - p.im, nx_gap: nx_ratio - (p.x - p.im),
    efp, ln_tt: lnTT,
    rel_prices: {                                              // (22'), (23')
      rpx: { domestic: p.r_bar - r, efp, tt: (1 - p.nu) * lnTT },
      rpim: { domestic: p.r_bar - r, efp, tt: -p.nu * lnTT },
    },
    ...levels,
    demand,
  };
}

/** ∂nx/∂efp (celda J125 de la hoja ampliada): el modelo es lineal (= engine nx_efp_slope). */
export function nxEfpSlope(p, solver) {
  return solver(p, makeShocks({ efp: 1.0 })).nx_ratio - solver(p, makeShocks({})).nx_ratio;
}

/** Shock de cuenta de capital: efp_ka = −ka / (∂nx/∂efp)  (W19, J127; D-30). */
const KA_EFP_WARN = 0.10;     // aviso si el efp equivalente a ka supera 10 p.p. (D-30)

export function withCapitalAccount(p, s, solver) {
  const slope = nxEfpSlope(p, solver);
  const extra = [];
  let efpKa;
  if (Math.abs(slope) < 1e-12) {
    efpKa = 0.0;
    extra.push(notice("ka_no_effect", "Las exportaciones netas no responden a efp " +
      "(∂nx/∂efp = 0): el shock de cuenta de capital no se puede trasladar " +
      "al tipo de cambio y se ignora.", slope, "D-30", "error"));
  } else {
    efpKa = -s.ka / slope;
    if (Math.abs(efpKa) > KA_EFP_WARN) {
      const pc = (v, d) => `${(v * 100).toFixed(d)}%`;
      extra.push(notice("ka_large_efp", `El flujo de capitales ka = ${pc(s.ka, 2)} exige un efp ` +
        `de ${pc(efpKa, 1)} para que NX cambie en −ka: las exportaciones netas ` +
        `apenas responden al tipo de cambio (∂nx/∂efp = ${slope.toFixed(3)}).`, efpKa, "D-30"));
    }
  }
  const res = solver(p, makeShocks({ ...s, ka: 0.0, efp: s.efp + efpKa }));
  res.ka = s.ka;
  res.efp_ka = efpKa;
  res.coeffs.nx_efp = slope;
  res.notices = [...res.notices, ...extra];
  return res;
}

/** Modelo del paper (ec. 24–30). Con extensiones activas delega en el ampliado. */
export function solveOpenFlexible(p, s) {
  if (s.ka) return withCapitalAccount(p, s, solveOpenFlexible);
  if (usesExtensions(p, s)) return solveOpenExpanded(p, s);
  const c = coeffs(p);
  const efp = efpTotal(s), lnTT = lnTTTotal(s);
  const fp = s.gp - c.mpc * s.tp;
  const den = c.k / c.D - c.b_RRgap;                           // (29), con k de D-15

  const comp = {                                               // Fig. 4, componentes (a)–(f)
    expectations: c.b_RRpi * s.pie_gap / den,
    supply: -c.b_RRss * s.ss / den,
    fiscal: (fp / c.D) / den,
    monetary: s.r_disc / den,
    efp_domestic: c.b_RRefp * efp / den,
    efp_exchange: (c.eta_nx / c.D) * efp / den,
    terms_of_trade: (c.eta_nx_t * lnTT / c.D) / den,
  };
  const gap = sumValues(comp);                                 // (29)

  const pi_e = p.pi_star + s.pie_gap;
  const pi = pi_e + (gap - s.ss) / p.eta + p.theta * efp;      // (26)
  const r = (p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * gap - c.b_RRss * s.ss
    + c.b_RRefp * efp + s.r_disc);                             // (27)
  const i = r + pi;
  const q = efp + p.r_bar - r;                                 // paridad, D-04

  return {
    mode: "flexible",
    gap, pi, pi_e, r, i,
    ...externalBlock(p, c, s, gap, r, q, efp, lnTT),
    components: comp,
    coeffs: { den, fp, eml: emlValue(c, p, den), ...c },
    notices: openChecks(p, c, den),
  };
}

/** Tipo de cambio nominal fijo (D-06). β_π, β_gap, β_efp y r_disc no intervienen. */
export function solveOpenFixed(p, s) {
  requireNoExtensions(p, s);
  const c = coeffs(p);
  const efp = efpTotal(s), lnTT = lnTTTotal(s);
  const fp = s.gp - c.mpc * s.tp;
  const slope = (p.phi_Ir + c.eta_nx) / p.eta;
  const denF = c.k + slope;

  const comp = {
    supply: slope * s.ss / denF,
    fiscal: fp / denF,
    efp: (p.phi_Ir * (1 - p.theta) - c.eta_nx * p.theta) * efp / denF,
    terms_of_trade: c.eta_nx_t * lnTT / denF,
  };
  const gap = sumValues(comp);

  const pe = piExt(p) + s.pi_ext_gap;
  const pi = pe + (gap - s.ss) / p.eta + p.theta * efp;        // Phillips anclada en π^EXT
  const i = p.r_bar + pe + efp;                                // paridad con tipo nominal fijo
  const r = i - pi;
  const q = pe - pi;

  return {
    mode: "fixed",
    gap, pi, pi_e: pe, r, i,
    ...externalBlock(p, c, s, gap, r, q, efp, lnTT),
    components: comp,
    coeffs: { den: denF, fp, ...c },
    notices: fixedChecks(p, c, denF),
  };
}

// --------------------------------------------------------------------------- ampliada

/** Coeficientes de la RR con suavizado ρ (A5b, corregido por D-16: −ρθ). */
export function rrCoeffs(p, c) {
  const rho = p.rho_smooth;
  return {
    b_pi: (1 - rho) * c.b_RRpi,
    b_gap: (1 - rho) * c.b_RRgap - rho / p.eta,
    b_ss: (1 - rho) * c.b_RRss - rho / p.eta,
    b_efp: (1 - rho) * c.b_RRefp - rho * p.theta,
  };
}

/** Coeficientes de la hoja ampliada (J98, J101, J103, J106, J95). */
export function expandedCoeffs(p, c, rr) {
  const one_sp = 1.0 + p.spread_policy;
  const J98 = (1.0 - c.mpc * (1.0 - tauC(p)) - p.phi_Icyc - p.g_cyc + p.im_cyc
    - c.eta_nx * p.spread_gap / one_sp);
  const J101 = p.phi_Cr + p.phi_Ir - c.eta_nx / one_sp;
  const J106 = c.eta_nx * (1.0 + p.spread_efp / one_sp);
  const J103 = one_sp * rr.b_gap + p.spread_gap;
  return { J98, J101, J103, J106, J95: J98 / J101 - J103, one_sp };
}

export const steadyStateNominalRate = (p) => p.r_bar + p.pi_star;

/** Equilibrio de un periodo del modelo ampliado. iPrev = tasa nominal anterior. */
export function solveOpenExpanded(p, s, iPrev = null) {
  const c = coeffs(p);
  const rr = rrCoeffs(p, c);
  const e = expandedCoeffs(p, c, rr);
  if (iPrev === null || iPrev === undefined) iPrev = steadyStateNominalRate(p);
  if (s.ka) return withCapitalAccount(p, s, (p_, s_) => solveOpenExpanded(p_, s_, iPrev));   // D-30
  const efp = efpTotal(s), lnTT = lnTTTotal(s);
  const fp = s.gp - c.mpc * s.tp;
  const pi_e = p.pi_star + s.pie_gap;
  const smooth = p.rho_smooth * (iPrev - pi_e - p.r_bar);      // parte de r̃^DISC (A5b)

  const comp = {
    expectations: e.one_sp * rr.b_pi * s.pie_gap / e.J95,
    supply: -e.one_sp * rr.b_ss * s.ss / e.J95,                // D-19
    fiscal: (fp / e.J101) / e.J95,
    private_demand: ((s.dd_c + s.dd_i) / e.J101) / e.J95,
    monetary: e.one_sp * s.r_disc / e.J95,
    smoothing: e.one_sp * smooth / e.J95,
    efp_domestic: (e.one_sp * rr.b_efp + p.spread_efp) * efp / e.J95,
    efp_exchange: (e.J106 / e.J101) * efp / e.J95,
    terms_of_trade: (c.eta_nx_t * lnTT / e.J101) / e.J95,
  };
  const gap = sumValues(comp);

  const pi = pi_e + (gap - s.ss) / p.eta + p.theta * efp;      // (26)
  const u = (rr.b_pi * s.pie_gap + rr.b_gap * gap - rr.b_ss * s.ss + rr.b_efp * efp
    + s.r_disc + smooth);                                      // (A5b)
  const r = p.r_bar + u;
  const i = r + pi;
  const spread = p.spread_0 + p.spread_gap * gap + p.spread_policy * u + p.spread_efp * efp;
  const v = e.one_sp * u + p.spread_gap * gap + p.spread_efp * efp;
  const q = efp - u;
  const rpx = q + (1 - p.nu) * lnTT;
  const rpim = q - p.nu * lnTT;

  const demand = {
    C: c.mpc * ((1 - tauC(p)) * gap - s.tp) + p.phi_Cr * v + s.dd_c,
    I: p.phi_Icyc * gap + p.phi_Ir * v + s.dd_i,               // D-13
    G: p.g_cyc * gap + s.gp,
    X: p.eta_x * rpx,
    IM: p.im_cyc * gap + p.eta_im * rpim,
  };
  demand.NX = demand.X - demand.IM;
  const levels = {
    Y: p.Y_P * (1 + gap),
    C: p.Y_P * (p.c_lr + demand.C),
    I: p.Y_P * (p.psi + demand.I),
    G: p.Y_P * (p.gamma + demand.G),
    X: p.Y_P * (p.x + demand.X),
    IM: p.Y_P * (p.im + demand.IM),
  };
  levels.NX = levels.X - levels.IM;
  const nx_ratio = p.x - p.im + demand.NX;

  const dgap = e.one_sp / e.J95;
  const du = rr.b_gap * dgap + 1.0;
  const di = du + dgap / p.eta;
  const eml = c.eta_nx * du + p.im_cyc * dgap;
  const lam = p.rho_smooth * di;                               // D-20

  const rrPref = {};
  for (const [k, val] of Object.entries(rr)) rrPref[`rr_${k}`] = val;
  return {
    mode: "flexible", model: "expanded",
    gap, pi, pi_e, r, i,
    spread, r_credit: r + spread,
    q, q_index: 100.0 * (1.0 + q), rpx, rpim,
    nx_ratio, nx_baseline: p.x - p.im, nx_gap: nx_ratio - (p.x - p.im),
    efp, ln_tt: lnTT, i_prev: iPrev,
    rel_prices: {
      rpx: { domestic: -u, efp, tt: (1 - p.nu) * lnTT },
      rpim: { domestic: -u, efp, tt: -p.nu * lnTT },
    },
    ...levels,
    components: comp,
    demand,
    coeffs: {
      den: e.J95, fp, eml, d_r_d_disc: du, d_i_d_disc: di, lambda: lam,
      ...e, ...rrPref, ...c,
    },
    notices: openChecksExpanded(p, c, e, du, di, eml, lam),
  };
}

// --------------------------------------------------------------------------- punto de entrada

export const SOLVERS = Object.freeze({
  closed: solveClosed,
  flexible: solveOpenFlexible,
  fixed: solveOpenFixed,
});

/** solve(params, shocks, mode). shocks puede ser un objeto parcial. */
export function solve(p, s = {}, mode = "flexible") {
  const fn = SOLVERS[mode];
  if (!fn) throw new Error(`Modo desconocido '${mode}'; válidos: ${Object.keys(SOLVERS).sort().join(", ")}`);
  return fn(p, makeShocks(s));
}

/** Aplana un resultado a {clave: número} + lista ordenada de códigos (= engine.cli.flatten). */
export function flatten(res) {
  const out = {};
  for (const [k, v] of Object.entries(res)) {
    if (typeof v === "boolean" || v === null || v === undefined) continue;
    if (typeof v === "number") out[k] = v;
    else if ((k === "components" || k === "demand" || k === "coeffs") && typeof v === "object") {
      for (const [kk, vv] of Object.entries(v)) if (typeof vv === "number") out[`${k}.${kk}`] = vv;
    } else if (k === "rel_prices") {
      for (const [a, d] of Object.entries(v)) {
        for (const [b, vv] of Object.entries(d)) out[`rel_prices.${a}.${b}`] = vv;
      }
    }
  }
  out.notices = (res.notices || []).map((n) => n.code).sort();
  return out;
}
