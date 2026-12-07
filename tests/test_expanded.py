"""Etapa 3 — modelo ampliado (Macronia) y suavizado de tasas.

1. Réplica literal de las fórmulas de la hoja ampliada (columna W) frente al motor, con
   shocks aleatorios no nulos (la hoja solo publica escenarios con shocks nulos).
2. El modelo ampliado contiene al del paper como caso particular.
3. Ecuaciones estructurales con ρ > 0 e i_{t−1} arbitrario (verifica D-16).
"""
import numpy as np
import pytest

from engine.model.expanded import solve_open_expanded
from engine.model.open_economy import solve_open_flexible
from engine.model.params import Params, Shocks, coeffs, params_from_preset
from tests.test_identities import random_params, random_shocks

TOL = 1e-11


def sheet_formulas(p: Params, sh: dict) -> dict:
    """Fórmulas de 'OPTIONAL FULL MODEL APPENDIX', transcritas celda a celda."""
    F52, H52, K52, F58, I58 = p.beta_pi, p.beta_gap, p.beta_efp, p.eta, p.theta
    F64 = F52; I64 = (F52 - 1) / F58 + H52; K64 = (F52 - 1) / F58; H66 = (F52 - 1) * I58 + K52
    F26, I26, F32, I32 = p.eta_x, p.nu, p.im_cyc, p.eta_im
    K44 = F26 - I32; H46 = F26 * (1 - I26) + I32 * I26
    I8, K8, P8 = 1 - p.sigma_cyc, p.tau_c, p.phi_Cr
    I14, K14, I19 = p.phi_Icyc, p.phi_Ir, p.g_cyc
    F71, I71, K71 = p.spread_0, p.spread_gap, p.spread_policy
    N8 = (1 - K8) * I8; N14 = N8 + I14
    J98 = 1 - (N14 + I19 + (K44 / (1 + K71)) * I71 - F32)
    J101 = P8 + K14 - (K44 / (1 + K71))
    J103 = (1 + K71) * I64 + I71
    J106 = K44 * (1 + (1 / (1 + K71)))
    J95 = J98 / J101 - J103
    C34, C31, C13 = p.r_bar, p.pi_star, p.Y_P
    G8, F14, F19, C21, C22 = p.c_lr, p.psi, p.gamma, p.x, p.im
    W5, W6, W8, W9 = sh["dd_c"], sh["dd_i"], sh["gp"], sh["tp"]
    W4 = W5 + W6 + W8 - I8 * W9
    # cuenta de capital (D-30): J125 = ∂(NX/Y^P)/∂efp, transcrita literalmente; J127 = 1/J125
    J122 = (((H66 * (1 + K71) + 1) / J95) + ((K44 * (1 + (1 / (1 + K71)))) / J101) / J95)
    J125 = ((F26 - F26 * ((I64 * J122 + H66)))
            - (+I32 - I32 * ((I64 * J122 + H66)) + F32 * J122))
    J127 = 1 / J125
    W20, W21, W22 = sh["efp"], 0.0, sh.get("ka", 0.0)
    W19 = W20 + W21 - W22 * J127
    W12, W13, W16, W24 = sh["ss"], sh["pie_gap"], sh["r_disc"], sh["ln_tt"]
    W35 = (1 + K71) * (F64 * W13) / J95
    W40 = (1 + K71) * K64 * W12                       # la hoja omite /J95 (D-19)
    W43 = W4 * (1 / J101) / J95
    W50 = (1 + K71) * W16 / J95
    W55 = (((H66 * (1 + K71) + 1) / J95) + ((K44 * (1 + (1 / (1 + K71)))) / J101) / J95) * W19
    W62 = ((H46 * W24) / J101) / J95
    W67 = W35 - W40 + W43 + W50 + W55 + W62
    W74 = (C31 + W13) + (1 / F58) * (W67 - W12) + I58 * W19
    W80 = C34 + F64 * W13 + I64 * W67 - K64 * W12 + H66 * W19 + W16
    W84 = F71 + I71 * W67 + K71 * (W80 - C34) + W19
    W89 = W80 + W84
    W94 = (C34 - W80) + W19 + (1 - I26) * W24
    W100 = (C34 - W80) + W19 - I26 * W24
    W113 = C13 * (1 + W67)
    W114 = C13 * (G8 + I8 * ((1 - K8) * W67 - W9) + P8 * (W89 - (C34 + F71)) + W5)
    W115 = C13 * (F14 + I14 * W67 + K14 * (W89 - (C34 + F71))) + W6   # D-13: W6 en niveles
    W116 = C13 * (F19 + I19 * W67 + W8)
    W118 = C13 * (C21 - F26 * (W80 - C34) + F26 * W19 + F26 * (1 - I26) * W24)
    W119 = C13 * (C22 + F32 * W67 - I32 * (W80 - C34) + I32 * W19 - I32 * I26 * W24)
    W124 = (W118 - W119) / C13
    return {"efp": W19, "J125": J125, "nx_ratio": W124, "gap": W67, "pi": W74, "r": W80, "spread": W84, "r_credit": W89, "rpx": W94,
            "rpim": W100, "Y": W113, "C": W114, "I": W115, "G": W116, "X": W118, "IM": W119,
            "J95": J95}


SHOCK_NAMES = ["gp", "tp", "ss", "pie_gap", "r_disc", "efp", "ln_tt", "dd_c", "dd_i", "ka"]


def _sheet_cases(n=200, seed=11, zero=()):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        sh = {k: (0.0 if k in zero else rng.uniform(-0.04, 0.04)) for k in SHOCK_NAMES}
        out.append(sh)
    return out


def test_sheet_replication_without_known_bugs():
    """Con ss = 0 y d_I = 0 (los dos puntos con errores en la hoja), el motor coincide con
    la hoja en todas las variables."""
    p = params_from_preset("macronia_expanded")
    for sh in _sheet_cases(zero=("ss", "dd_i")):
        ref = sheet_formulas(p, sh)
        res = solve_open_expanded(p, Shocks(**sh))
        assert res["coeffs"]["J95"] == pytest.approx(ref["J95"], rel=1e-12)
        for k in ("efp", "nx_ratio", "gap", "pi", "r", "spread", "r_credit", "rpx", "rpim",
                  "Y", "C", "I", "G", "X", "IM"):
            assert res[k] == pytest.approx(ref[k], rel=1e-10, abs=1e-12), k


def test_sheet_supply_shock_bug_d19():
    """D-19: con ss ≠ 0 la hoja incumple Y = C+I+G+X−IM; el motor la cumple."""
    p = params_from_preset("macronia_expanded")
    sh = {k: 0.0 for k in SHOCK_NAMES} | {"ss": 0.01}
    ref = sheet_formulas(p, sh)
    sheet_gap_identity = ref["Y"] - (ref["C"] + ref["I"] + ref["G"] + ref["X"] - ref["IM"])
    assert abs(sheet_gap_identity) > 1e-3 * p.Y_P
    res = solve_open_expanded(p, Shocks(ss=0.01))
    assert res["Y"] == pytest.approx(res["C"] + res["I"] + res["G"] + res["NX"], rel=1e-12)


def test_sheet_investment_shock_in_levels_d13():
    """D-13: la hoja suma d_I en niveles (W115 = …+W6); el motor, en % de Y^P."""
    p = params_from_preset("macronia_expanded")
    sh = {k: 0.0 for k in SHOCK_NAMES} | {"dd_i": 0.01}
    ref = sheet_formulas(p, sh)
    res = solve_open_expanded(p, Shocks(dd_i=0.01))
    assert res["gap"] == pytest.approx(ref["gap"], rel=1e-12)       # el gap sí coincide
    assert res["I"] - ref["I"] == pytest.approx(0.01 * p.Y_P - 0.01, rel=1e-9)


def test_paper_model_is_special_case():
    """Con las extensiones a 0, el modelo ampliado coincide con el del paper (§2)."""
    rng = np.random.default_rng(21)
    for _ in range(200):
        p, s = random_params(rng, "flexible"), random_shocks(rng)
        a, b = solve_open_flexible(p, s), solve_open_expanded(p, s)
        for k in ("gap", "pi", "r", "i", "q", "rpx", "rpim", "nx_ratio", "Y", "C", "I", "G", "X", "IM"):
            assert b[k] == pytest.approx(a[k], rel=1e-10, abs=1e-12), k
        assert b["coeffs"]["eml"] == pytest.approx(a["coeffs"]["eml"], rel=1e-10)
        assert sorted(n["code"] for n in b["notices"]) == sorted(n["code"] for n in a["notices"])


def random_expanded(rng):
    p = random_params(rng, "flexible").with_(
        phi_Cr=rng.uniform(-0.8, 0), phi_Icyc=rng.uniform(0, 0.5), g_cyc=rng.uniform(-0.3, 0.3),
        spread_0=rng.uniform(0, 0.03), spread_gap=rng.uniform(-0.2, 0.2),
        spread_policy=rng.uniform(-0.3, 0.5), spread_efp=rng.uniform(0, 1.5),
        rho_smooth=rng.uniform(0, 0.95))
    s = random_shocks(rng)
    s = Shocks(**{**s.__dict__, "dd_c": rng.uniform(-0.03, 0.03), "dd_i": rng.uniform(-0.03, 0.03)})
    return p, s, rng.uniform(-0.02, 0.15)


def test_expanded_structural_equations():
    """Ecuaciones estructurales con extensiones, ρ > 0 e i_{t−1} arbitrario.
    La regla de Taylor (A4) se comprueba en su forma explícita: valida D-16 (−ρθ)."""
    rng = np.random.default_rng(31)
    for _ in range(300):
        p, s, i_prev = random_expanded(rng)
        r = solve_open_expanded(p, s, i_prev=i_prev)
        c = coeffs(p)
        efp, tt = s.efp_total, s.ln_tt_total
        pi_e = p.pi_star + s.pie_gap
        rho = p.rho_smooth
        taylor = (rho * i_prev + (1 - rho) * (p.r_bar + pi_e + p.beta_pi * (r["pi"] - p.pi_star)
                  + p.beta_gap * r["gap"] + p.beta_efp * efp) + s.r_disc)
        assert r["i"] == pytest.approx(taylor, abs=TOL)                                   # (A4)
        assert r["pi"] == pytest.approx(pi_e + (r["gap"] - s.ss) / p.eta + p.theta * efp, abs=TOL)
        u = r["r"] - p.r_bar
        assert r["spread"] == pytest.approx(p.spread_0 + p.spread_gap * r["gap"]
                                            + p.spread_policy * u + p.spread_efp * efp, abs=TOL)
        assert r["q"] == pytest.approx(efp - u, abs=TOL)
        assert r["Y"] == pytest.approx(r["C"] + r["I"] + r["G"] + r["NX"], rel=1e-11)
        d = r["demand"]
        assert d["C"] + d["I"] + d["G"] + d["NX"] == pytest.approx(r["gap"], abs=TOL)
        assert sum(r["components"].values()) == pytest.approx(r["gap"], abs=TOL)


def test_expanded_disc_response_and_eml():
    rng = np.random.default_rng(41)
    for _ in range(100):
        p, s, i_prev = random_expanded(rng)
        a = solve_open_expanded(p, s, i_prev)
        b = solve_open_expanded(p, Shocks(**{**s.__dict__, "r_disc": s.r_disc - 0.01}), i_prev)
        assert (a["r"] - b["r"]) / 0.01 == pytest.approx(a["coeffs"]["d_r_d_disc"], abs=1e-8)
        assert (a["i"] - b["i"]) / 0.01 == pytest.approx(a["coeffs"]["d_i_d_disc"], abs=1e-8)
        assert (b["nx_ratio"] - a["nx_ratio"]) / 0.01 == pytest.approx(a["coeffs"]["eml"], abs=1e-8)


def test_sheet_capital_account_d30():
    """D-30: el coeficiente J125/J127 de la hoja y el efp inducido por la cuenta de capital
    (W19 = W20 + W21 − W22·J127) coinciden con el motor; la balanza cuadra: ΔNX = −ka."""
    p = params_from_preset("macronia_expanded")
    zero = {k: 0.0 for k in SHOCK_NAMES}
    ref = sheet_formulas(p, zero | {"ka": -0.01})
    assert 1 / ref["J125"] == pytest.approx(1.1523937701405411, rel=1e-13)   # valor de la hoja
    res = solve_open_expanded(p, Shocks(ka=-0.01))
    assert res["coeffs"]["nx_efp"] == pytest.approx(ref["J125"], rel=1e-12)
    assert res["efp"] == pytest.approx(ref["efp"], rel=1e-12)
    assert res["nx_gap"] == pytest.approx(0.01, abs=1e-14)
    # con todos los demás shocks también: la salida de capital se compensa en la balanza comercial
    for sh in _sheet_cases(n=50, seed=12, zero=("ss", "dd_i")):
        base = solve_open_expanded(p, Shocks(**{**sh, "ka": 0.0}))
        with_ka = solve_open_expanded(p, Shocks(**sh))
        assert with_ka["nx_ratio"] - base["nx_ratio"] == pytest.approx(-sh["ka"], abs=1e-13)
    # también en el modelo del paper (sin extensiones)
    q = params_from_preset("paper_open")
    a, b = solve_open_flexible(q, Shocks()), solve_open_flexible(q, Shocks(ka=0.02))
    assert b["nx_ratio"] - a["nx_ratio"] == pytest.approx(-0.02, abs=1e-14)


def test_capital_account_only_flexible():
    from engine.model.solver import solve
    for mode in ("closed", "fixed"):
        with pytest.raises(NotImplementedError):
            solve(params_from_preset("paper_open"), {"ka": 0.01}, mode)
