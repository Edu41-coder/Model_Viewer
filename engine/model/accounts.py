"""Cuentas satélite y métricas de riesgo de la hoja ampliada (Macronia; etapa 11, D-30).

A partir del equilibrio de un periodo (tipo de cambio flexible) se construyen, en términos
nominales, las cuentas que la hoja *TANNER EXPANDED SIMPLE MODEL* presenta en:
- *Fiscal and CB Dashboard* (filas 3–77, modo A): cuentas fiscales, deuda pública,
  financiamiento y balance del banco central;
- *External Sector Dashboard* (filas 3–95, modo A): precios externos, tipo de cambio nominal,
  balanza de pagos en dólares, deuda externa, posición de inversión internacional y
  suficiencia de reservas;
- *Streamlined Dashboard* (filas 77–153): probabilidad y valor en riesgo (VaR) de los shocks
  externos (efp y términos de intercambio) y su impacto en el gap.

Los saldos iniciales de la hoja (deuda, reservas, posición externa…) se expresan como
proporción de Y^P (moneda nacional) o del PIB del periodo anterior en dólares (Y^P/S₋₁),
de modo que valen para cualquier calibración. Correcciones respecto a la hoja (D-30):
deuda a corto plazo sin doble cómputo de la variación de reservas (J48), reservas en meses
de importaciones (J95 usa exportaciones), cuantil del 10 % (N132 usa 9,1 %) y ajuste de la
tasa en dólares también en el escenario base (J38 apunta a una celda vacía).
"""
from __future__ import annotations

from dataclasses import dataclass, fields

from .normal import cdf, inv_cdf
from .params import Params, Shocks


@dataclass(frozen=True)
class AccountsParams:
    # --- precios externos y tipo de cambio (C35, C54, C61; V159)
    S_prev: float = 3.0              # tipo de cambio nominal del periodo anterior (moneda/USD)
    pi_ext_base: float = 0.01        # inflación externa de referencia
    r_ext_bar: float = 0.005         # tasa real externa de referencia (r̄ = r̄^EXT + rp̄)
    usd_rate_fix: float = 1.0        # 1: la tasa en USD no recoge la inflación externa por TT
    # --- fiscal (H15, J45, J46)
    gov_debt_prev: float = 0.5       # deuda pública inicial, proporción de Y^P
    fin_dom_share: float = 0.2       # financiamiento interno / total
    fin_cb_share: float = 0.5865958154345313   # banco central / financiamiento interno
    # --- banco central (H83–H93, J61, J76, H146, H148)
    base_currency: float = 0.02365712938373594  # efectivo de referencia / Y^P
    base_deposits: float = 0.02      # depósitos y otros / Y^P
    base_other: float = 0.00016129032266464925  # otros pasivos / patrimonio, / Y^P
    md_gap: float = 1.5              # demanda de dinero: semielasticidad al gap
    md_pi: float = 1.0               # … a la inflación
    md_i: float = -0.7               # … a la tasa nominal
    m2_mult: float = 6.0             # multiplicador M2 / base monetaria
    nir_prev: float = 0.03225806453292985   # reservas netas iniciales (moneda nacional) / Y^P
    cb_gov_prev: float = 0.0008064516133232462  # crédito al gobierno inicial / Y^P
    # --- sector externo: proporciones del PIB anterior en USD = Y^P/S₋₁ (H68, J35, J43, J44, H80)
    ext_debt_prev: float = 0.2899521531100483
    transfers: float = 0.014516129039818432
    fdi: float = 0.0012096774199848693
    equity: float = 0.0012096774199848693
    niip_prev: float = -0.6048387099924346
    growth_lr: float = 0.01          # crecimiento de largo plazo (J76)
    amort_share: float = 0.1         # amortización / deuda externa (J89)
    st_debt_share: float = 0.5       # deuda a corto plazo inicial / deuda externa (H92)
    # --- riesgo (Streamlined Dashboard N83, N84, N99, N100, P135, R135)
    var_sd_efp: float = 0.035
    var_sd_tt: float = 0.07
    var_mean_tt: float = 0.0
    var_corr: float = 0.0            # correlación efp–TT de los escenarios (0 = independientes)
    var_corr_b: float = -0.2         # caso (b) del «doble golpe»
    var_corr_c: float = -0.4         # caso (c)

    @classmethod
    def from_dict(cls, d: dict | None) -> "AccountsParams":
        names = {f.name for f in fields(cls)}
        return cls(**{k: float(v) for k, v in (d or {}).items() if k in names and v is not None})


def accounts_from_preset(preset: dict, overrides: dict | None = None) -> AccountsParams:
    """Valores del bloque "accounts" del preset (si lo hay) sobre los de Macronia."""
    vals = {k: v["value"] if isinstance(v, dict) else v for k, v in (preset.get("accounts") or {}).items()}
    return AccountsParams.from_dict({**vals, **(overrides or {})})


ACCOUNTS_PARAM_NAMES = tuple(f.name for f in fields(AccountsParams))
VAR_LEVELS = (0.01, 0.05, 0.10)


def _fiscal_cb(p: Params, s: Shocks, res: dict, A: AccountsParams, S: float, fx_usd: float) -> dict:
    """Fiscal and CB Dashboard, modo A (filas 3–77)."""
    Y_P = p.Y_P
    pi, gap, r = res["pi"], res["gap"], res["r"]
    spread = res.get("spread", 0.0)
    P = 100.0 * (1.0 + pi) / (1.0 + p.pi_star)                                   # J3
    ngdp = res["Y"] * P / 100.0                                                   # J4
    rev = Y_P * (p.tau + p.tau_c * gap + s.tp) * P / 100.0                        # J9
    exp_ = res["G"] * P / 100.0                                                   # J10
    pb = rev - exp_                                                               # J11
    ig = r + pi + spread                                                          # J17
    d0 = A.gov_debt_prev * Y_P                                                    # H15
    debt = (1.0 / (1.0 - 0.5 * ig)) * (d0 * (1.0 + ig) - pb - ig * 0.5 * d0)    # J15
    interest = d0 * ig + ig * 0.5 * (debt - d0)                                   # J12
    ob = pb - interest                                                            # J13
    fin = -ob                                                                     # J39
    fin_dom = A.fin_dom_share * fin                                               # J40
    fin_cb = A.fin_dom_share * A.fin_cb_share * fin                               # J41 (H43 = N)
    fin_ext = fin - fin_dom                                                       # J42
    md = (1.0 + A.md_pi * (pi - p.pi_star) + A.md_gap * gap
          + A.md_i * (r + pi - p.r_bar - p.pi_star))                              # J59, J60
    currency = A.base_currency * Y_P * md
    deposits = A.base_deposits * Y_P * md
    other = A.base_other * Y_P                                                    # J61
    base_money = currency + deposits + other                                      # J58
    nir = A.nir_prev * Y_P + fx_usd * S                                           # J65
    cb_gov = fin_cb + A.cb_gov_prev * Y_P                                         # J67
    other_dom = base_money - nir - cb_gov                                         # J68 (J69 = 0)
    return {
        "price_level": P, "ngdp": ngdp,
        "fiscal": {"revenue": rev, "expenditure": exp_, "primary_balance": pb, "interest": interest,
                   "overall_balance": ob, "debt": debt, "debt_prev": d0, "rate": ig,
                   "revenue_cyc": Y_P * p.tau_c * gap * P / 100.0,               # J20
                   "expenditure_cyc": Y_P * p.g_cyc * gap * P / 100.0,           # J21
                   "financing": fin, "fin_domestic": fin_dom, "fin_cb": fin_cb, "fin_external": fin_ext},
        "fiscal_pct": {"revenue": rev / ngdp, "expenditure": exp_ / ngdp, "primary_balance": pb / ngdp,
                       "interest": interest / ngdp, "overall_balance": ob / ngdp, "debt": debt / ngdp,
                       "debt_prev": A.gov_debt_prev, "financing": fin / ngdp,
                       "fin_domestic": fin_dom / ngdp, "fin_cb": fin_cb / ngdp, "fin_external": fin_ext / ngdp},
        "cb": {"currency": currency, "deposits": deposits, "other_liab": other, "base_money": base_money,
               "nir": nir, "credit_gov": cb_gov, "other_domestic": other_dom,
               "domestic_credit": cb_gov + other_dom,
               "reserves_m2": nir / (A.m2_mult * base_money)},                    # J77
    }


def _external(p: Params, s: Shocks, res: dict, A: AccountsParams, fin_ext: float, ngdp: float) -> dict:
    """External Sector Dashboard, modo A (filas 3–95)."""
    nu = p.nu
    px = s.ln_tt + s.px_dev                       # W25: el ln TT directo se atribuye al precio de exportación
    pm = s.pim_dev                                # W26
    pext = (1.0 + A.pi_ext_base) * (1.0 + px) ** nu * (1.0 + pm) ** (1.0 - nu) - 1.0   # J12
    s_ppp = A.S_prev * (1.0 + res["pi"]) / (1.0 + pext)                          # J14
    S = s_ppp * (1.0 + res["q"])                                                  # J15
    s_ref = A.S_prev * (1.0 + p.pi_star) / (1.0 + A.pi_ext_base)                  # C62
    gx = (1.0 + px) * (S / s_ref) - 1.0                                           # J17
    gm = (1.0 + pm) * (S / s_ref) - 1.0                                           # J21
    x_usd = res["X"] * (1.0 + gx) / S                                             # J18, J19
    im_usd = res["IM"] * (1.0 + gm) / S                                           # J22, J23
    tb = x_usd - im_usd                                                           # J29
    rp_bar = p.r_bar - A.r_ext_bar
    i_usd = ((1.0 + A.r_ext_bar) * (1.0 + rp_bar) * (1.0 + pext) * (1.0 + s.r_ext_dev)
             * (1.0 + s.rp_dev + s.efp) - 1.0
             - A.usd_rate_fix * (pext - A.pi_ext_base))                           # J38 (W155)
    u0 = p.Y_P / A.S_prev                                                         # PIB anterior en USD
    fx = s.fx_res * u0                                                            # J55
    transfers = A.transfers * u0                                                  # J35
    fdi, equity = A.fdi * u0, A.equity * u0                                       # J43, J44
    pca = tb + transfers                                                          # J37 (J34 = 0)
    nondebt = fdi + equity - fx                                                   # J84
    d0 = A.ext_debt_prev * u0                                                     # H68
    debt = (1.0 / (1.0 - 0.5 * i_usd)) * ((1.0 + i_usd) * d0 - pca - nondebt - i_usd * 0.5 * d0)  # J68
    interest = -(d0 * i_usd + i_usd * 0.5 * (debt - d0))                          # J33
    ca = tb + interest + transfers                                                # J28
    fa = -ca + fx                                                                 # J40 = J42 (J41 = 0)
    bonds_pub = fin_ext / S / 2.0                                                 # J46
    loans_pub = fin_ext / S / 2.0                                                 # J50
    st_flow = fa - fdi - equity - bonds_pub - loans_pub                           # J48 corregida (D-30)
    gdp_usd = ngdp / S                                                            # J70
    reserves = A.nir_prev * p.Y_P / A.S_prev + fx                                 # J87
    st_debt = A.st_debt_share * d0 + st_flow                                      # J92
    ds_pca = ((res["r"] - A.growth_lr) / (1.0 + A.growth_lr)) * (debt / gdp_usd) - nondebt / gdp_usd  # J77
    niip = A.niip_prev * u0 + ca                                                  # J80
    return {
        "S": S, "S_ppp": s_ppp, "S_ref": s_ref, "pext": pext, "px": px, "pm": pm, "i_usd": i_usd,
        "bop": {"exports": x_usd, "imports": im_usd, "trade_balance": tb, "interest": interest,
                "transfers": transfers, "current_account": ca, "primary_ca": pca,
                "financial_account": fa, "fdi": fdi, "equity": equity, "bonds_public": bonds_pub,
                "loans_public": loans_pub, "short_term": st_flow, "reserves_change": fx},
        "bop_pct": {"exports": x_usd / gdp_usd, "imports": im_usd / gdp_usd,
                    "trade_balance": tb / gdp_usd, "interest": interest / gdp_usd,
                    "transfers": transfers / gdp_usd, "current_account": ca / gdp_usd,
                    "financial_account": fa / gdp_usd, "reserves_change": fx / gdp_usd},
        "debt": {"gdp_usd": gdp_usd, "ext_debt": debt, "ext_debt_prev": d0, "ext_debt_gdp": debt / gdp_usd,
                 "primary_ca_gdp": pca / gdp_usd, "interest_gdp": interest / gdp_usd,
                 "nondebt_gdp": nondebt / gdp_usd, "ds_primary_ca": ds_pca,
                 "pca_gap": ds_pca - pca / gdp_usd,                                # J78
                 "niip": niip, "niip_gdp": niip / gdp_usd},
        "reserves": {"usd": reserves, "amortization": A.amort_share * debt,
                     "years_of_amortization": reserves / (A.amort_share * debt),   # J90
                     "short_term_debt": st_debt, "to_short_term_debt": reserves / st_debt,  # J93
                     "months_of_imports": reserves / (im_usd / 12.0)},             # J95 corregida
    }


def accounts(p: Params, s: Shocks, res: dict, A: AccountsParams, base_other_domestic: float | None = None) -> dict:
    """Cuentas satélite de un escenario. `res` es el equilibrio con tipo flexible."""
    nu = p.nu
    px, pm = s.ln_tt + s.px_dev, s.pim_dev
    pext = (1.0 + A.pi_ext_base) * (1.0 + px) ** nu * (1.0 + pm) ** (1.0 - nu) - 1.0
    S = A.S_prev * (1.0 + res["pi"]) / (1.0 + pext) * (1.0 + res["q"])
    fx_usd = s.fx_res * p.Y_P / A.S_prev
    fcb = _fiscal_cb(p, s, res, A, S, fx_usd)
    ext = _external(p, s, res, A, fcb["fiscal"]["fin_external"], fcb["ngdp"])
    if base_other_domestic is not None:                                          # J71
        fcb["cb"]["sterilization"] = fcb["cb"]["other_domestic"] - base_other_domestic
    return {**fcb, **ext}


def scenario_accounts(p: Params, scenarios: list[Shocks], results: list[dict], A: AccountsParams,
                      solver) -> list[dict]:
    """Cuentas de varios escenarios; la esterilización se mide respecto al equilibrio sin
    shocks (en la hoja, H68 = valor del escenario base sin shocks)."""
    base = accounts(p, Shocks(), solver(p, Shocks()), A)
    ref = base["cb"]["other_domestic"]
    return [accounts(p, s, r, A, ref) for s, r in zip(scenarios, results)]


def risk_metrics(p: Params, res: dict, A: AccountsParams, solver) -> dict:
    """Streamlined Dashboard, filas 77–153. efp y ln TT son los del equilibrio (incluido el
    efp inducido por la cuenta de capital, N22). El impacto en el gap usa ∂gap/∂efp (J122) y
    ∂gap/∂lnTT (H46/J101/J95), obtenidos del propio modelo (lineal)."""
    g0 = solver(p, Shocks())["gap"]
    d_efp = solver(p, Shocks(efp=1.0))["gap"] - g0
    d_tt = solver(p, Shocks(ln_tt=1.0))["gap"] - g0
    efp, tt = res["efp"], res["ln_tt"]
    mean_efp = tt * A.var_corr if tt < 0 else 0.0                                 # N82
    out = {"d_gap_d_efp": d_efp, "d_gap_d_tt": d_tt,
           "efp": {"value": efp, "mean": mean_efp,
                   "prob": 1.0 - cdf(efp, mean_efp, A.var_sd_efp)},               # N81
           "tt": {"value": tt, "prob": cdf(tt, A.var_mean_tt, A.var_sd_tt)}}      # N98
    out["joint_prob"] = out["efp"]["prob"] * out["tt"]["prob"]                    # N119
    for lv in VAR_LEVELS:
        key = f"{round(lv * 100)}"
        v_efp = inv_cdf(1.0 - lv, mean_efp, A.var_sd_efp)                         # N85–N87
        v_tt = inv_cdf(lv, A.var_mean_tt, A.var_sd_tt)                            # N101–N103
        endo = v_tt * A.var_corr                                                  # N106–N108
        out["efp"][f"var_{key}"] = v_efp
        out["efp"][f"gap_{key}"] = d_efp * v_efp                                  # N89–N91
        out["tt"][f"var_{key}"] = v_tt
        out["tt"][f"efp_endo_{key}"] = endo
        out["tt"][f"gap_{key}"] = d_tt * v_tt + d_efp * endo                      # N111–N113
    cases = []
    for corr in (A.var_corr, A.var_corr_b, A.var_corr_c):                         # N135, P135, R135
        c = {"corr": corr}
        for lv in VAR_LEVELS:
            key = f"{round(lv * 100)}"
            v_tt = inv_cdf(lv, 0.0, A.var_sd_tt)                                  # N130–N132 (10 %: D-30)
            endo = max(v_tt * corr, 0.0)                                          # N136–N138
            c[f"efp_endo_{key}"] = endo
            c[f"gap_{key}"] = d_tt * v_tt + d_efp * endo                          # N141–N143
        cases.append(c)
    out["double_whammy"] = cases
    return out
