"""Etapa 3 — dinámica, curvas de los gráficos, barridos, multiplicadores, EML y estado
estacionario de la sección 3."""
import numpy as np
import pytest

from engine.model import analysis as an
from engine.model.dynamic import shock_profile, simulate
from engine.model.expanded import solve_open_expanded
from engine.model.params import Shocks, load_preset, params_from_preset
from engine.model.solver import solve, solve_preset
from engine.model.steady_state import long_run_closed, long_run_open
from tests.test_expanded import random_expanded

# --------------------------------------------------------------------------- dinámica


def test_shock_profiles():
    assert shock_profile("impulse", 1, 5) == [0, 1, 0, 0, 0]
    assert shock_profile("temporary", 1, 6, duration=2) == [0, 1, 1, 0, 0, 0]
    assert shock_profile("permanent", 2, 4, start=2) == [0, 0, 2, 2]
    assert shock_profile("ar1", 1, 4, persistence=0.5) == [0, 1, 0.5, 0.25]
    with pytest.raises(ValueError):
        shock_profile("nada", 1, 3)


def test_dynamic_without_smoothing_equals_static():
    p = params_from_preset("paper_open")
    T = 8
    path = shock_profile("ar1", -0.04, T, persistence=0.6)
    sim = simulate(p, {"ln_tt": path}, T)
    for t in range(T):
        st = solve(p, {"ln_tt": path[t]}, "flexible")
        assert sim["series"]["gap"][t] == pytest.approx(st["gap"], abs=1e-14)


def test_dynamic_chains_previous_rate_and_converges():
    """Con ρ > 0 cada periodo usa i_{t−1} del anterior; tras un impulso todo vuelve al
    estado estacionario."""
    p = params_from_preset("macronia_expanded", rho_smooth=0.7)
    T = 60
    sim = simulate(p, {"r_disc": shock_profile("impulse", -0.01, T)}, T)
    for t in range(1, T):
        assert sim["periods"][t]["i_prev"] == pytest.approx(sim["series"]["i"][t - 1], abs=1e-15)
    assert sim["series"]["gap"][0] == pytest.approx(0.0, abs=1e-15)
    assert sim["series"]["gap"][1] > 0                      # relajación: el gap sube
    assert abs(sim["series"]["gap"][-1]) < 1e-8
    assert sim["series"]["i"][-1] == pytest.approx(p.r_bar + p.pi_star, abs=1e-8)


def test_dynamic_root_lambda_d20():
    """D-20: sin shocks, i_t − i* = λ·(i_{t−1} − i*); con la calibración del paper y ρ = 0.7
    la dinámica es explosiva y oscilante, y se avisa."""
    for pid, rho, kw, code in [("macronia_expanded", 0.7, {}, None),
                               ("paper_open", 0.5, {}, "dynamic_oscillating"),
                               ("paper_open", 0.7, {}, "dynamic_unstable")]:
        p = params_from_preset(pid, rho_smooth=rho, **kw)
        T = 8
        sim = simulate(p, {"r_disc": shock_profile("impulse", -0.01, T)}, T)
        lam = sim["periods"][0]["coeffs"]["lambda"]
        i_ss = p.r_bar + p.pi_star
        i = sim["series"]["i"]
        for t in range(3, T):
            assert (i[t] - i_ss) == pytest.approx(lam * (i[t - 1] - i_ss), rel=1e-8, abs=1e-14)
        codes = {n["code"] for n in sim["notices"]}
        assert (code in codes) if code else not codes & {"dynamic_unstable", "dynamic_oscillating"}


def test_dynamic_smoothing_satisfies_explicit_taylor_rule():
    """A4 explícita en cada periodo de una simulación con extensiones (valida D-16)."""
    rng = np.random.default_rng(5)
    for _ in range(20):
        p, _, _ = random_expanded(rng)
        T = 12
        paths = {k: list(rng.uniform(-0.03, 0.03, T)) for k in ("gp", "efp", "ln_tt", "r_disc")}
        sim = simulate(p, paths, T)
        i_prev = p.r_bar + p.pi_star
        for t, r in enumerate(sim["periods"]):
            rho = p.rho_smooth
            taylor = rho * i_prev + (1 - rho) * (p.r_bar + p.pi_star + p.beta_pi * (r["pi"] - p.pi_star)
                                                 + p.beta_gap * r["gap"] + p.beta_efp * paths["efp"][t]) \
                + paths["r_disc"][t]
            assert r["i"] == pytest.approx(taylor, abs=1e-11)
            i_prev = r["i"]


def test_dynamic_rejects_smoothing_without_taylor():
    p = params_from_preset("fixed_er", rho_smooth=0.5)
    with pytest.raises(ValueError):
        simulate(p, {"gp": [0.0, 0.01]}, 2, mode="fixed")


def test_dynamic_wrong_path_length():
    with pytest.raises(ValueError):
        simulate(params_from_preset("paper_open"), {"gp": [0.0]}, 3)


# --------------------------------------------------------------------------- curvas

CURVE_CASES = [("paper_closed", "closed", {"gp": 0.01, "r_disc": -0.01}),
               ("paper_open", "flexible", {"ln_tt": -0.04, "efp": 0.04}),
               ("fixed_er", "fixed", {"gp": 0.01, "efp": 0.012, "ss": 0.01}),
               ("macronia_expanded", "flexible", {"gp": 0.01, "efp": 0.02, "dd_i": -0.01})]


@pytest.mark.parametrize("pid,mode,shocks", CURVE_CASES)
def test_is_rr_intersect_at_equilibrium(pid, mode, shocks):
    p = params_from_preset(pid)
    eq = solve(p, shocks, mode)
    cur = an.is_rr_curves(p, shocks, mode, [eq["gap"]])
    assert cur["IS"][0] == pytest.approx(eq["r"], abs=1e-12)
    assert cur["RR"][0] == pytest.approx(eq["r"], abs=1e-12)
    # y en otro punto no se cortan (pendientes distintas)
    other = an.is_rr_curves(p, shocks, mode, [eq["gap"] + 0.02])
    assert abs(other["IS"][0] - other["RR"][0]) > 1e-6


def test_is_rr_intersect_with_smoothing():
    rng = np.random.default_rng(9)
    for _ in range(50):
        p, s, i_prev = random_expanded(rng)
        eq = solve_open_expanded(p, s, i_prev)
        cur = an.is_rr_curves(p, s, "flexible", [eq["gap"]], i_prev=i_prev)
        assert cur["IS"][0] == pytest.approx(eq["r"], abs=1e-11)
        assert cur["RR"][0] == pytest.approx(eq["r"], abs=1e-11)


@pytest.mark.parametrize("pid,mode,shocks", CURVE_CASES)
def test_phillips_passes_through_equilibrium(pid, mode, shocks):
    p = params_from_preset(pid)
    eq = solve(p, shocks, mode)
    assert an.phillips_curve(p, shocks, mode, [eq["gap"]])["pi"][0] == pytest.approx(eq["pi"], abs=1e-12)


def test_taylor_and_nx_lines_pass_through_equilibrium():
    p = params_from_preset("paper_open")
    sh = {"ln_tt": -0.04, "efp": 0.04, "gp": 0.01}
    eq = solve(p, sh, "flexible")
    assert an.taylor_curve(p, sh, eq["gap"], [eq["pi"]])["i"][0] == pytest.approx(eq["i"], abs=1e-12)
    line = an.nx_q_line(p, sh, eq["gap"], [eq["q"]])
    assert line["nx_ratio"][0] == pytest.approx(eq["nx_ratio"], abs=1e-12)
    assert line["q_index"][0] == pytest.approx(eq["q_index"], abs=1e-10)


# --------------------------------------------------------------------------- barridos, multiplicadores, EML


def test_sweep_parameter_and_shock():
    p = params_from_preset("paper_open")
    sw = an.sweep(p, {}, "flexible", "ln_tt", [-0.04, 0.0])
    assert sw["gap"][0] == pytest.approx(solve(p, {"ln_tt": -0.04}, "flexible")["gap"])
    sw2 = an.sweep(p, {"gp": 0.01}, "flexible", "eta", [0.7, 2.0], outputs=("gap", "pi"))
    assert sw2["pi"][1] == pytest.approx(solve(p.with_(eta=2.0), {"gp": 0.01}, "flexible")["pi"])
    with pytest.raises(KeyError):
        an.sweep(p, {}, "flexible", "no_existe", [1])


@pytest.mark.parametrize("pid,mode", [("paper_closed", "closed"), ("paper_open", "flexible"),
                                      ("fixed_er", "fixed"), ("macronia_expanded", "flexible")])
def test_multipliers_are_linear_effects(pid, mode):
    p = params_from_preset(pid)
    m = an.multipliers(p, mode)
    base = solve(p, {}, mode)
    for sh, eff in m.items():
        r = solve(p, {sh: 0.013}, mode)
        assert r["gap"] - base["gap"] == pytest.approx(0.013 * eff["gap"], abs=1e-12), sh


def test_paper_fiscal_multiplier_closed():
    """Texto p. 12: multiplicador del gasto con respuesta monetaria = 0.7 (Fig. 1)."""
    m = an.multipliers(params_from_preset("paper_closed"), "closed")
    assert round(m["gp"]["gap"], 1) == 0.7


def test_eml_map_sign_regions():
    p = params_from_preset("paper_open")
    mp = an.eml_map(p, [0.05, 0.8, 2.0], [0.0, 0.3, 1.5])
    assert mp["eml"][0][1] > 0            # sin efecto renta y η_nx > 0: siempre mejora
    assert mp["eml"][2][0] < 0            # η_nx pequeño y im_cyc grande: empeora (Fig. 7 dcha.)
    base = solve(p, {}, "flexible")["coeffs"]["eml"]
    mp2 = an.eml_map(p, [p.eta_x - p.eta_im], [p.im_cyc])
    assert mp2["eml"][0][0] == pytest.approx(base, rel=1e-12)


# --------------------------------------------------------------------------- estado estacionario (sección 3)

def _deep(pid):
    v = {k: e["value"] for k, e in load_preset(pid)["params"].items()}
    return v, {k: v[k] for k in ("A_N", "A_X", "P_X", "L", "alpha", "tau", "r_bar", "delta", "c_lr")}


@pytest.mark.parametrize("pid", ["paper_open", "fixed_er", "macronia_expanded"])
def test_long_run_open_reproduces_preset(pid):
    v, deep = _deep(pid)
    lr = long_run_open(**deep)
    for k in ("Y_P", "psi", "x", "im"):
        assert lr["to_params"][k] == pytest.approx(v[k], rel=1e-9), k
    assert lr["mpk_net"] == pytest.approx(v["r_bar"], rel=1e-9)       # (44)
    assert lr["wage_ratio"] == pytest.approx(1.0, rel=1e-9)
    assert lr["notices"] == []
    # los valores devueltos alimentan el modelo sin violar la identidad de largo plazo
    res = solve_preset(pid, **{k: lr["to_params"][k] for k in ("Y_P", "psi", "x", "im")})
    assert "long_run_identity" not in [n["code"] for n in res["notices"]]


def test_long_run_open_exogenous_labor_reproduces_sheet():
    p = load_preset("paper_open")
    v, deep = _deep("paper_open")
    deep.update({k: e["value"] for k, e in p["sheet_long_run"].items() if k != "L_N"})
    lr = long_run_open(**deep, L_N=p["sheet_long_run"]["L_N"]["value"], labor_mode="exogenous")
    assert lr["Y"] == pytest.approx(v["Y_P"], rel=1e-10)
    assert lr["wage_ratio"] == pytest.approx(2.8628, abs=1e-3)
    assert [n["code"] for n in lr["notices"]] == ["wage_gap"]


def test_dutch_disease_mechanism():
    """Con igualación salarial, una subida de P_X reasigna empleo al sector exportador,
    eleva x y el PIB potencial (medido en unidades de no transables)."""
    _, deep = _deep("paper_open")
    a = long_run_open(**deep)
    b = long_run_open(**{**deep, "P_X": 1.2})
    assert b["L_X"] > a["L_X"]
    assert b["x"] > a["x"]
    assert b["Y"] > a["Y"]
    assert b["psi"] == pytest.approx(a["psi"], rel=1e-12)   # K/Y no depende de la tecnología


def test_long_run_closed_reproduces_preset():
    v = {k: e["value"] for k, e in load_preset("paper_closed")["params"].items()}
    lr = long_run_closed(v["A"], v["rho_time"], v["tau"], v["L"], v["delta"], v["alpha"])
    assert lr["Y"] == pytest.approx(v["Y_P"], rel=1e-12)
    assert lr["mpk_net"] == pytest.approx(v["rho_time"], rel=1e-12)   # (38)
    assert lr["c_lr"] == pytest.approx(v["c_lr"], rel=1e-12)
