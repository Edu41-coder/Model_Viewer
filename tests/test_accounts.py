"""Cuentas satélite y riesgo de la hoja ampliada (etapa 11, D-30).

`sheet_cells` transcribe literalmente, celda a celda, la columna alt(i) (L) de las hojas
*Fiscal and CB Dashboard* y *External Sector Dashboard* (modo A) con los saldos iniciales en
niveles (columna H). Cada error de la hoja se reproduce con un indicador, de modo que:
- con los indicadores en «hoja» y shocks nulos se recuperan los valores guardados en el libro;
- con los indicadores corregidos, la transcripción coincide con engine/model/accounts.py para
  shocks no nulos cualesquiera.
"""
import math

import numpy as np
import pytest

from engine.model.accounts import AccountsParams, accounts, risk_metrics, scenario_accounts
from engine.model.normal import cdf, inv_cdf
from engine.model.params import Shocks, params_from_preset
from engine.model.solver import solve

Y_P_SHEET = 1239.9999993541767          # C13 = C47
FX_SHEET = -1.4271154187846637          # External Sector Dashboard!L55 (constante pegada)


def macronia():
    return params_from_preset("macronia_expanded").with_(Y_P=Y_P_SHEET)


def flex(p, s):
    return solve(p, s, "flexible")


def sheet_cells(p, s, res, *, tax_twice=False, st_double=False, months_exports=False,
                usd_fix=True):
    """Columna alt(i), modo A. Indicadores = errores de la hoja (D-30):
    tax_twice: FCB!L9 suma dos veces el shock de impuestos (Y9); J9 y N9 una sola.
    st_double: ESD!L48 vuelve a sumar L55 (ya incluida en L40 = −L28 + L55).
    months_exports: ESD!L95 divide las reservas por las exportaciones (L30), no importaciones.
    usd_fix=False: ESD!J38 (columna base) apunta a X155, vacía: sin ajuste de la tasa en USD."""
    C31, C34, C35, C36 = p.pi_star, p.r_bar, 0.005, p.r_bar - 0.005
    C54, C56, C57, C61, I26 = 0.01, 100.0, 100.0, 3.0, p.nu
    C62 = C61 * (1 + C31) / (1 + C54)
    Y9, Y67, Y74, Y80, Y84 = s.tp, res["gap"], res["pi"], res["r"], res["spread"]
    Y106, Y113, Y116, Y118, Y119 = res["q"], res["Y"], res["G"], res["X"], res["IM"]
    Y20, Y21 = s.efp, 0.0
    Y25, Y26 = s.ln_tt + s.px_dev, s.pim_dev
    K8 = p.tau_c
    # --- Fiscal and CB Dashboard
    L3 = 100 * (1 + Y74) / (1 + C31)
    L4 = Y113 * L3 / 100
    L9 = Y_P_SHEET * (p.tau + K8 * Y67 + Y9 + (Y9 if tax_twice else 0.0)) * L3 / 100
    L10 = Y116 * L3 / 100
    L11 = L9 - L10
    L17 = Y80 + Y74 + Y84
    H15 = 619.9999996770883
    L15 = (1 / (1 - 0.5 * L17)) * (H15 * (1 + L17) - L11 - L17 * 0.5 * H15)
    L12 = H15 * L17 + L17 * 0.5 * (L15 - H15)
    L13 = L11 - L12
    L39 = -L13
    L40 = 0.2 * L39
    L41 = 0.2 * 0.5865958154345313 * L39
    L42 = L39 - L40
    H83 = 1.83342752628464 * 16
    md = 1 + (Y74 - C31) + 1.5 * Y67 - 0.7 * (Y80 + Y74 - C34 - C31)
    L59 = H83 * md
    L60 = 0.02 * Y_P_SHEET * md
    L58 = L59 + L60 + 0.2
    # --- External Sector Dashboard
    H6, H7 = C56 / (1 + C54), C57 / (1 + C54)
    H10 = H6 ** I26 * H7 ** (1 - I26)
    E6 = H6 * (1 + C54) * (1 + Y25)
    E7 = H7 * (1 + C54) * (1 + Y26)
    E10 = E6 ** I26 * E7 ** (1 - I26)
    E12 = E10 / H10 - 1
    E14 = C61 * (1 + Y74) / (1 + E12)
    E15 = E14 * (1 + Y106)
    E17 = (E6 / C56) * (E15 / C62) - 1
    E19 = Y118 * (1 + E17) / E15
    E21 = (E7 / C57) * (E15 / C62) - 1
    E23 = Y119 * (1 + E21) / E15
    E29 = E19 - E23
    E35 = 6.0
    E37 = E29 + E35
    Y150 = E12
    E38 = ((1 + C35) * (1 + C36) * (1 + E12) * (1 + Y20) * (1 + Y21) - 1) - (Y150 - 0.01 if usd_fix else 0.0)
    E55 = s.fx_res * Y_P_SHEET / C61
    E43 = E44 = 0.5
    E84 = E43 + E44 - E55
    H68 = 119.846889889734
    E68 = (1 / (1 - 0.5 * E38)) * ((1 + E38) * H68 - E37 - E84 - E38 * 0.5 * H68)
    E33 = -(H68 * E38 + E38 * 0.5 * (E68 - H68))
    E28 = E29 + E33 + E35
    E40 = -E28 + E55
    E46 = E50 = L42 / E15 / 2
    E48 = E40 - E43 - E44 - E46 - E50 + (E55 if st_double else 0.0)
    E70 = L4 / E15
    E87 = 40 / C61 + E55                       # H87 = FCB!H65 / H14
    E92 = 0.5 * H68 + E48
    E30 = E19
    E95 = E87 / ((E30 if months_exports else E23) / 12)
    L65 = 40 + E55 * E15
    L67 = L41 + 1
    L68 = L58 - L65 - L67
    return {"L9": L9, "L15": L15, "L12": L12, "L13": L13, "L42": L42, "L58": L58, "L65": L65,
            "L68": L68, "L71": L68 - 7.666953570547012, "L77": L65 / (6 * L58),
            "E15": E15, "E28": E28, "E38": E38, "E48": E48, "E68": E68, "E71": E68 / E70,
            "E80": -250 + E28, "E87": E87, "E90": E87 / (0.1 * E68), "E93": E87 / E92, "E95": E95}


def app_cells(p, s, res, A=None):
    A = A or AccountsParams()
    ref = accounts(p, Shocks(), flex(p, Shocks()), A)["cb"]["other_domestic"]
    a = accounts(p, s, res, A, ref)
    return {"L9": a["fiscal"]["revenue"], "L15": a["fiscal"]["debt"], "L12": a["fiscal"]["interest"],
            "L13": a["fiscal"]["overall_balance"], "L42": a["fiscal"]["fin_external"],
            "L58": a["cb"]["base_money"], "L65": a["cb"]["nir"], "L68": a["cb"]["other_domestic"],
            "L71": a["cb"]["sterilization"], "L77": a["cb"]["reserves_m2"],
            "E15": a["S"], "E28": a["bop"]["current_account"], "E38": a["i_usd"],
            "E48": a["bop"]["short_term"], "E68": a["debt"]["ext_debt"], "E71": a["debt"]["ext_debt_gdp"],
            "E80": a["debt"]["niip"], "E87": a["reserves"]["usd"],
            "E90": a["reserves"]["years_of_amortization"], "E93": a["reserves"]["to_short_term_debt"],
            "E95": a["reserves"]["months_of_imports"]}


# --------------------------------------------------------------------------- valores del libro

def test_workbook_values_alt_i():
    """Valores guardados en el libro (alt(i): intervención cambiaria L55, shocks nulos)."""
    p = macronia()
    s = Shocks(fx_res=FX_SHEET * 3 / Y_P_SHEET)
    res = flex(p, s)
    sh = sheet_cells(p, s, res, st_double=True, months_exports=True)
    stored = {"L65": 35.570290259514934, "L68": 12.096663311032078, "L71": 4.429709740485066,
              "L77": 0.10910829341620393, "L58": 54.33484040763778, "L15": 668.3116879636148,
              "E68": 120.85610601305498, "E87": 11.90621791454867, "E90": 0.9851565061398345,
              "E93": 0.2530334928715467, "E95": 1.4610316379263577, "E80": -253.43633154210562,
              "E48": -12.869524219072412}
    for k, v in stored.items():
        assert sh[k] == pytest.approx(v, rel=1e-12, abs=1e-12), k
    app = app_cells(p, s, res)
    for k in ("L65", "L68", "L71", "L77", "L58", "L15", "E68", "E87", "E90", "E80"):
        assert app[k] == pytest.approx(stored[k], rel=1e-12), k
    # desviaciones documentadas (D-30): J48 sin doble cómputo y J95 con importaciones
    assert app["E48"] - stored["E48"] == pytest.approx(-FX_SHEET, rel=1e-12)
    assert app["E95"] == pytest.approx(stored["E95"] * res["X"] / res["IM"], rel=1e-12)


def test_workbook_base_column():
    """Columna base (J): J38 sin ajuste (X155 vacía); con shocks nulos el ajuste es ≈ 0."""
    p = macronia()
    res = flex(p, Shocks())
    sh = sheet_cells(p, Shocks(), res, usd_fix=False)
    app = app_cells(p, Shocks(), res)
    assert sh["E38"] == pytest.approx(0.03027575000000038, rel=1e-13)
    assert app["E38"] == pytest.approx(sh["E38"], abs=1e-15)
    assert app["L58"] == pytest.approx(54.33484040763778, rel=1e-12)
    assert app["E28"] == pytest.approx(-3.4582670945771383, rel=1e-12)


# --------------------------------------------------------------------------- shocks no nulos

def _random_shocks(rng):
    return Shocks(gp=rng.uniform(-0.02, 0.02), tp=rng.uniform(-0.02, 0.02),
                  ss=rng.uniform(-0.01, 0.01), r_disc=rng.uniform(-0.01, 0.01),
                  efp=rng.uniform(-0.03, 0.03), ln_tt=rng.uniform(-0.08, 0.04),
                  px_dev=rng.uniform(-0.03, 0.03), pim_dev=rng.uniform(-0.03, 0.03),
                  fx_res=rng.uniform(-0.005, 0.005), ka=rng.uniform(-0.02, 0.02))


@pytest.mark.parametrize("seed", range(8))
def test_sheet_replication_with_shocks(seed):
    rng = np.random.default_rng(seed)
    p = macronia()
    s = _random_shocks(rng)
    res = flex(p, s)
    sh = sheet_cells(p, s, res)
    app = app_cells(p, s, res)
    for k, v in sh.items():
        assert app[k] == pytest.approx(v, rel=1e-11, abs=1e-11), k
    # los errores de la hoja cambian exactamente lo documentado
    assert sheet_cells(p, s, res, months_exports=True)["E95"] == pytest.approx(
        sh["E95"] * app_x_over_im(p, s), rel=1e-11)
    assert sheet_cells(p, s, res, tax_twice=True)["L9"] - sh["L9"] == pytest.approx(Y_P_SHEET * s.tp * 100 * (1 + res["pi"]) / (1 + p.pi_star) / 100, rel=1e-10)
    assert sheet_cells(p, s, res, st_double=True)["E48"] - sh["E48"] == pytest.approx(s.fx_res * Y_P_SHEET / 3, rel=1e-10)
    nofix = sheet_cells(p, s, res, usd_fix=False)
    assert nofix["E38"] - sh["E38"] == pytest.approx(app_pext(p, s) - 0.01, rel=1e-9, abs=1e-15)


def app_x_over_im(p, s):
    a = accounts(p, s, flex(p, s), AccountsParams())
    return a["bop"]["imports"] / a["bop"]["exports"]


def app_pext(p, s):
    return accounts(p, s, flex(p, s), AccountsParams())["pext"]


def test_scaling_with_Y_P():
    """Los saldos iniciales son proporciones: duplicar Y^P duplica los niveles y no los ratios."""
    s = Shocks(ln_tt=-0.04, efp=0.01, fx_res=-0.002, ka=0.01)
    p1 = macronia()
    p2 = p1.with_(Y_P=2 * p1.Y_P)
    a1 = accounts(p1, s, flex(p1, s), AccountsParams())
    a2 = accounts(p2, s, flex(p2, s), AccountsParams())
    assert a2["debt"]["ext_debt"] == pytest.approx(2 * a1["debt"]["ext_debt"], rel=1e-12)
    assert a2["debt"]["ext_debt_gdp"] == pytest.approx(a1["debt"]["ext_debt_gdp"], rel=1e-12)
    assert a2["fiscal_pct"]["debt"] == pytest.approx(a1["fiscal_pct"]["debt"], rel=1e-12)


def test_identities():
    rng = np.random.default_rng(42)
    for pid in ("macronia_expanded", "paper_open", "bolivia"):
        p = params_from_preset(pid)
        scen = [Shocks(), _random_shocks(rng), _random_shocks(rng)]
        results = [flex(p, s) for s in scen]
        for s, a in zip(scen, scenario_accounts(p, scen, results, AccountsParams(), flex)):
            b = a["bop"]
            assert b["current_account"] == pytest.approx(b["trade_balance"] + b["interest"] + b["transfers"], abs=1e-9)
            # balanza de pagos: CA + FA(sin reservas) − Δreservas = 0
            fa_ex = b["fdi"] + b["equity"] + b["bonds_public"] + b["loans_public"] + b["short_term"]
            assert b["current_account"] + fa_ex - b["reserves_change"] == pytest.approx(0.0, abs=1e-9)
            f = a["fiscal"]
            assert f["fin_domestic"] + f["fin_external"] == pytest.approx(-f["overall_balance"], abs=1e-9)
            # acumulación de deuda pública (regla de medio periodo)
            assert f["debt"] - f["debt_prev"] == pytest.approx(-f["overall_balance"], abs=1e-9)
            cb = a["cb"]
            assert cb["nir"] + cb["credit_gov"] + cb["other_domestic"] == pytest.approx(cb["base_money"], abs=1e-9)
            d = a["debt"]
            nondebt = b["fdi"] + b["equity"] - b["reserves_change"]
            assert d["ext_debt"] - d["ext_debt_prev"] == pytest.approx(-(b["current_account"] + nondebt), abs=1e-9)
        assert scenario_accounts(p, scen, results, AccountsParams(), flex)[0]["cb"]["sterilization"] == pytest.approx(0, abs=1e-9)


def test_ka_changes_nx_not_reserves():
    """D-30: un flujo de cuenta financiera ka se absorbe con el tipo de cambio (ΔNX = −ka),
    sin variación de reservas."""
    p = macronia()
    a0 = accounts(p, Shocks(), flex(p, Shocks()), AccountsParams())
    s = Shocks(ka=0.01)
    r = flex(p, s)
    a1 = accounts(p, s, r, AccountsParams())
    assert r["nx_ratio"] - flex(p, Shocks())["nx_ratio"] == pytest.approx(-0.01, rel=1e-10)
    assert a1["bop"]["reserves_change"] == 0 and a1["reserves"]["usd"] == pytest.approx(a0["reserves"]["usd"])
    assert a1["bop"]["current_account"] < a0["bop"]["current_account"]


# --------------------------------------------------------------------------- riesgo

def test_normal_matches_excel():
    assert inv_cdf(0.99, 0, 0.035) == 0.08142217559142943
    for x in (-3.1, -0.5, 0.0, 0.7, 2.4):
        assert cdf(x) == pytest.approx(0.5 * math.erfc(-x / math.sqrt(2)), abs=2e-15)
        assert inv_cdf(cdf(x)) == pytest.approx(x, abs=1e-12)


def test_var_cells():
    p = macronia()
    A = AccountsParams()
    rm = risk_metrics(p, flex(p, Shocks()), A, flex)
    assert rm["efp"]["gap_1"] == pytest.approx(-0.0464867665114482, rel=1e-12)          # N89
    assert rm["tt"]["gap_1"] == pytest.approx(-0.044802055642503606, rel=1e-12)         # N111
    dw = rm["double_whammy"]
    assert dw[0]["gap_1"] == pytest.approx(-0.044802055642503606, rel=1e-12)            # N141
    assert dw[1]["gap_1"] == pytest.approx(-0.06339676224708289, rel=1e-12)             # P141
    assert dw[2]["gap_1"] == pytest.approx(-0.08199146885166217, rel=1e-12)             # R141
    assert dw[1]["gap_5"] == pytest.approx(-0.0448249358931706, rel=1e-12)              # P142
    # N143/R143: la hoja usa NORMINV(1 − 0,909) en lugar de NORMINV(0,10) (D-30)
    d_tt, d_efp = rm["d_gap_d_tt"], rm["d_gap_d_efp"]
    v = inv_cdf(1 - 0.909, 0, 0.07)              # N132
    assert d_tt * v == pytest.approx(-0.025702872136060317, rel=1e-12)
    assert d_tt * v + d_efp * max(v * -0.4, 0) == pytest.approx(-0.04703838272417893, rel=1e-12)
    assert dw[0]["gap_10"] != pytest.approx(-0.025702872136060317, rel=1e-6)
    # probabilidades del escenario: shocks nulos → ½ y ½
    assert rm["efp"]["prob"] == pytest.approx(0.5) and rm["joint_prob"] == pytest.approx(0.25)


def test_presets_accounts_block():
    from engine.model.accounts import accounts_from_preset
    from engine.model.params import load_preset
    assert accounts_from_preset(load_preset("macronia_expanded")) == AccountsParams()
    bo = accounts_from_preset(load_preset("bolivia"))
    assert bo.S_prev == 12.5 and bo.ext_debt_prev == AccountsParams().ext_debt_prev
    assert accounts_from_preset(load_preset("paper_open"), {"S_prev": 5}).S_prev == 5.0
