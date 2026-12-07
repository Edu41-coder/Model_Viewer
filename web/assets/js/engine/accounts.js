// Cuentas satélite y métricas de riesgo de la hoja ampliada (= engine/model/accounts.py; D-30).
// Mismo orden de operaciones que Python. Ver la documentación del módulo Python.
import { cdf, invCdf } from "./normal.js";
import { makeShocks, tauC } from "./params.js";

export const ACCOUNTS_DEFAULTS = Object.freeze({
  S_prev: 3.0, pi_ext_base: 0.01, r_ext_bar: 0.005, usd_rate_fix: 1.0,
  gov_debt_prev: 0.5, fin_dom_share: 0.2, fin_cb_share: 0.5865958154345313,
  base_currency: 0.02365712938373594, base_deposits: 0.02, base_other: 0.00016129032266464925,
  md_gap: 1.5, md_pi: 1.0, md_i: -0.7, m2_mult: 6.0,
  nir_prev: 0.03225806453292985, cb_gov_prev: 0.0008064516133232462,
  ext_debt_prev: 0.2899521531100483, transfers: 0.014516129039818432,
  fdi: 0.0012096774199848693, equity: 0.0012096774199848693, niip_prev: -0.6048387099924346,
  growth_lr: 0.01, amort_share: 0.1, st_debt_share: 0.5,
  var_sd_efp: 0.035, var_sd_tt: 0.07, var_mean_tt: 0.0, var_corr: 0.0, var_corr_b: -0.2, var_corr_c: -0.4,
});
export const ACCOUNTS_PARAM_NAMES = Object.freeze(Object.keys(ACCOUNTS_DEFAULTS));
const VAR_LEVELS = [0.01, 0.05, 0.10];

export function makeAccountsParams(values = {}) {
  const out = { ...ACCOUNTS_DEFAULTS };
  for (const [k, v] of Object.entries(values || {})) {
    if (k in ACCOUNTS_DEFAULTS && v !== null && v !== undefined) out[k] = Number(v);
  }
  return Object.freeze(out);
}

function fiscalCb(p, s, res, A, S, fxUsd) {
  const Y_P = p.Y_P;
  const pi = res.pi, gap = res.gap, r = res.r;
  const spread = res.spread ?? 0.0;
  const P = 100.0 * (1.0 + pi) / (1.0 + p.pi_star);
  const ngdp = res.Y * P / 100.0;
  const rev = Y_P * (p.tau + tauC(p) * gap + s.tp) * P / 100.0;
  const exp = res.G * P / 100.0;
  const pb = rev - exp;
  const ig = r + pi + spread;
  const d0 = A.gov_debt_prev * Y_P;
  const debt = (1.0 / (1.0 - 0.5 * ig)) * (d0 * (1.0 + ig) - pb - ig * 0.5 * d0);
  const interest = d0 * ig + ig * 0.5 * (debt - d0);
  const ob = pb - interest;
  const fin = -ob;
  const finDom = A.fin_dom_share * fin;
  const finCb = A.fin_dom_share * A.fin_cb_share * fin;
  const finExt = fin - finDom;
  const md = (1.0 + A.md_pi * (pi - p.pi_star) + A.md_gap * gap
    + A.md_i * (r + pi - p.r_bar - p.pi_star));
  const currency = A.base_currency * Y_P * md;
  const deposits = A.base_deposits * Y_P * md;
  const other = A.base_other * Y_P;
  const baseMoney = currency + deposits + other;
  const nir = A.nir_prev * Y_P + fxUsd * S;
  const cbGov = finCb + A.cb_gov_prev * Y_P;
  const otherDom = baseMoney - nir - cbGov;
  return {
    price_level: P, ngdp,
    fiscal: { revenue: rev, expenditure: exp, primary_balance: pb, interest, overall_balance: ob, debt,
      debt_prev: d0, rate: ig, revenue_cyc: Y_P * tauC(p) * gap * P / 100.0,
      expenditure_cyc: Y_P * p.g_cyc * gap * P / 100.0,
      financing: fin, fin_domestic: finDom, fin_cb: finCb, fin_external: finExt },
    fiscal_pct: { revenue: rev / ngdp, expenditure: exp / ngdp, primary_balance: pb / ngdp,
      interest: interest / ngdp, overall_balance: ob / ngdp, debt: debt / ngdp, debt_prev: A.gov_debt_prev,
      financing: fin / ngdp, fin_domestic: finDom / ngdp, fin_cb: finCb / ngdp, fin_external: finExt / ngdp },
    cb: { currency, deposits, other_liab: other, base_money: baseMoney, nir, credit_gov: cbGov,
      other_domestic: otherDom, domestic_credit: cbGov + otherDom,
      reserves_m2: nir / (A.m2_mult * baseMoney) },
  };
}

function external(p, s, res, A, finExt, ngdp) {
  const nu = p.nu;
  const px = s.ln_tt + s.px_dev;
  const pm = s.pim_dev;
  const pext = (1.0 + A.pi_ext_base) * (1.0 + px) ** nu * (1.0 + pm) ** (1.0 - nu) - 1.0;
  const sPpp = A.S_prev * (1.0 + res.pi) / (1.0 + pext);
  const S = sPpp * (1.0 + res.q);
  const sRef = A.S_prev * (1.0 + p.pi_star) / (1.0 + A.pi_ext_base);
  const gx = (1.0 + px) * (S / sRef) - 1.0;
  const gm = (1.0 + pm) * (S / sRef) - 1.0;
  const xUsd = res.X * (1.0 + gx) / S;
  const imUsd = res.IM * (1.0 + gm) / S;
  const tb = xUsd - imUsd;
  const rpBar = p.r_bar - A.r_ext_bar;
  const iUsd = ((1.0 + A.r_ext_bar) * (1.0 + rpBar) * (1.0 + pext) * (1.0 + s.r_ext_dev)
    * (1.0 + s.rp_dev + s.efp) - 1.0
    - A.usd_rate_fix * (pext - A.pi_ext_base));
  const u0 = p.Y_P / A.S_prev;
  const fx = s.fx_res * u0;
  const transfers = A.transfers * u0;
  const fdi = A.fdi * u0, equity = A.equity * u0;
  const pca = tb + transfers;
  const nondebt = fdi + equity - fx;
  const d0 = A.ext_debt_prev * u0;
  const debt = (1.0 / (1.0 - 0.5 * iUsd)) * ((1.0 + iUsd) * d0 - pca - nondebt - iUsd * 0.5 * d0);
  const interest = -(d0 * iUsd + iUsd * 0.5 * (debt - d0));
  const ca = tb + interest + transfers;
  const fa = -ca + fx;
  const bondsPub = finExt / S / 2.0;
  const loansPub = finExt / S / 2.0;
  const stFlow = fa - fdi - equity - bondsPub - loansPub;
  const gdpUsd = ngdp / S;
  const reserves = A.nir_prev * p.Y_P / A.S_prev + fx;
  const stDebt = A.st_debt_share * d0 + stFlow;
  const dsPca = ((res.r - A.growth_lr) / (1.0 + A.growth_lr)) * (debt / gdpUsd) - nondebt / gdpUsd;
  const niip = A.niip_prev * u0 + ca;
  return {
    S, S_ppp: sPpp, S_ref: sRef, pext, px, pm, i_usd: iUsd,
    bop: { exports: xUsd, imports: imUsd, trade_balance: tb, interest, transfers, current_account: ca,
      primary_ca: pca, financial_account: fa, fdi, equity, bonds_public: bondsPub, loans_public: loansPub,
      short_term: stFlow, reserves_change: fx },
    bop_pct: { exports: xUsd / gdpUsd, imports: imUsd / gdpUsd, trade_balance: tb / gdpUsd,
      interest: interest / gdpUsd, transfers: transfers / gdpUsd, current_account: ca / gdpUsd,
      financial_account: fa / gdpUsd, reserves_change: fx / gdpUsd },
    debt: { gdp_usd: gdpUsd, ext_debt: debt, ext_debt_prev: d0, ext_debt_gdp: debt / gdpUsd,
      primary_ca_gdp: pca / gdpUsd, interest_gdp: interest / gdpUsd, nondebt_gdp: nondebt / gdpUsd,
      ds_primary_ca: dsPca, pca_gap: dsPca - pca / gdpUsd, niip, niip_gdp: niip / gdpUsd },
    reserves: { usd: reserves, amortization: A.amort_share * debt,
      years_of_amortization: reserves / (A.amort_share * debt),
      short_term_debt: stDebt, to_short_term_debt: reserves / stDebt,
      months_of_imports: reserves / (imUsd / 12.0) },
  };
}

/** Cuentas satélite de un escenario (res = equilibrio con tipo flexible). */
export function accounts(p, s, res, A, baseOtherDomestic = null) {
  s = makeShocks(s);
  const nu = p.nu;
  const px = s.ln_tt + s.px_dev, pm = s.pim_dev;
  const pext = (1.0 + A.pi_ext_base) * (1.0 + px) ** nu * (1.0 + pm) ** (1.0 - nu) - 1.0;
  const S = A.S_prev * (1.0 + res.pi) / (1.0 + pext) * (1.0 + res.q);
  const fxUsd = s.fx_res * p.Y_P / A.S_prev;
  const fcb = fiscalCb(p, s, res, A, S, fxUsd);
  const ext = external(p, s, res, A, fcb.fiscal.fin_external, fcb.ngdp);
  if (baseOtherDomestic !== null) fcb.cb.sterilization = fcb.cb.other_domestic - baseOtherDomestic;
  return { ...fcb, ...ext };
}

export function scenarioAccounts(p, scenarios, results, A, solver) {
  const base = accounts(p, {}, solver(p, makeShocks({})), A);
  const ref = base.cb.other_domestic;
  return scenarios.map((s, k) => accounts(p, s, results[k], A, ref));
}

export function riskMetrics(p, res, A, solver) {
  const g0 = solver(p, makeShocks({})).gap;
  const dEfp = solver(p, makeShocks({ efp: 1.0 })).gap - g0;
  const dTt = solver(p, makeShocks({ ln_tt: 1.0 })).gap - g0;
  const efp = res.efp, tt = res.ln_tt;
  const meanEfp = tt < 0 ? tt * A.var_corr : 0.0;
  const out = {
    d_gap_d_efp: dEfp, d_gap_d_tt: dTt,
    efp: { value: efp, mean: meanEfp, prob: 1.0 - cdf(efp, meanEfp, A.var_sd_efp) },
    tt: { value: tt, prob: cdf(tt, A.var_mean_tt, A.var_sd_tt) },
  };
  out.joint_prob = out.efp.prob * out.tt.prob;
  for (const lv of VAR_LEVELS) {
    const key = String(Math.round(lv * 100));
    const vEfp = invCdf(1.0 - lv, meanEfp, A.var_sd_efp);
    const vTt = invCdf(lv, A.var_mean_tt, A.var_sd_tt);
    const endo = vTt * A.var_corr;
    out.efp[`var_${key}`] = vEfp;
    out.efp[`gap_${key}`] = dEfp * vEfp;
    out.tt[`var_${key}`] = vTt;
    out.tt[`efp_endo_${key}`] = endo;
    out.tt[`gap_${key}`] = dTt * vTt + dEfp * endo;
  }
  out.double_whammy = [A.var_corr, A.var_corr_b, A.var_corr_c].map((corr) => {
    const c = { corr };
    for (const lv of VAR_LEVELS) {
      const key = String(Math.round(lv * 100));
      const vTt = invCdf(lv, 0.0, A.var_sd_tt);
      const endo = Math.max(vTt * corr, 0.0);
      c[`efp_endo_${key}`] = endo;
      c[`gap_${key}`] = dTt * vTt + dEfp * endo;
    }
    return c;
  });
  return out;
}
