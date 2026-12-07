"""Etapa 2 — punto de control: reproducir las figuras del paper y las hojas de Tanner.

- Fig. 1–2 (cerrada) y hoja de tipo fijo: valores exactos de las celdas (tol. 1e-9).
- Fig. 4–6 (abierta flexible): cifras publicadas, dentro del redondeo de la figura.
"""
import pytest

from engine.model.params import load_preset, params_from_preset
from engine.model.solver import solve, solve_preset


def _cases(preset_id):
    return [pytest.param(preset_id, ref, id=f"{preset_id}:{ref['id']}")
            for ref in load_preset(preset_id)["reference"]]


@pytest.mark.parametrize("pid,ref", _cases("paper_closed") + _cases("fixed_er"))
def test_exact_sheet_scenarios(pid, ref):
    res = solve_preset(pid, ref["shocks"])
    for key, expected in ref["expected"].items():
        assert res[key] == pytest.approx(expected, abs=ref["tolerance"]), (key, res[key], expected)


def _fig6_cases():
    ref = load_preset("paper_open")["reference"][0]
    return [pytest.param(sc, ref["tolerance"], id=f"fig6:{sc['id']}") for sc in ref["scenarios"]]


@pytest.mark.parametrize("sc,tol", _fig6_cases())
def test_figure_6(sc, tol):
    res = solve_preset("paper_open", sc["shocks"])
    for key, expected in sc["expected"].items():
        t = tol["levels"] if key in {"Y", "C", "I", "G", "X", "IM"} else tol["rates"]
        assert res[key] == pytest.approx(expected, abs=t), (key, res[key], expected)


def test_figure_4_components():
    """Fig. 4: componente de términos de intercambio −0.55 % y de efp −0.98 %."""
    ref = load_preset("paper_open")["reference"][0]
    tol = ref["tolerance"]["components"]
    tt = solve_preset("paper_open", {"ln_tt": -0.04})["components"]
    assert tt["terms_of_trade"] == pytest.approx(-0.0055, abs=tol)
    efp = solve_preset("paper_open", {"efp": 0.04})["components"]
    assert efp["efp_domestic"] + efp["efp_exchange"] == pytest.approx(-0.0098, abs=tol)


def test_figure_2_text_values():
    """Texto p. 12: multiplicador del gasto con respuesta monetaria = 0.7; alt(ii) añade 0.4."""
    r1 = solve_preset("paper_closed", {"gp": 0.01})
    r2 = solve_preset("paper_closed", {"gp": 0.01, "r_disc": -0.01})
    assert round(100 * r1["components"]["fiscal"], 1) == 0.7
    assert round(100 * r2["components"]["monetary"], 1) == 0.4
    # Fig. 2, descomposición por demanda alt(i): C +0.2, I −0.5, G +1.0
    d = r1["demand"]
    assert (round(100 * d["C"], 1), round(100 * d["I"], 1), round(100 * d["G"], 1)) == (0.2, -0.5, 1.0)


def test_figure_6_demand_decomposition():
    """Fig. 6, descomposición por demanda en alt(ii): I −1.4, C −0.4 (texto p. 24)."""
    d = solve_preset("paper_open", {"ln_tt": -0.04, "efp": 0.04})["demand"]
    assert round(100 * d["I"], 1) == -1.4
    assert round(100 * d["C"], 1) == -0.4


def test_base_scenarios_notices():
    """Las dos calibraciones del paper incumplen la coherencia nominal de su nota 6 (D-18):
    una relajación sube la tasa nominal. El modo fijo no tiene regla de Taylor."""
    assert solve_preset("fixed_er")["notices"] == []
    for pid in ("paper_closed", "paper_open"):
        codes = [n["code"] for n in solve_preset(pid)["notices"]]
        assert codes == ["coherence_nominal"], pid


def test_d18_nominal_rate_rises_with_easing_in_paper_closed():
    a = solve_preset("paper_closed", {"gp": 0.01})
    b = solve_preset("paper_closed", {"gp": 0.01, "r_disc": -0.01})
    assert b["r"] < a["r"]          # la tasa real sí baja (coherencia real)
    assert b["i"] > a["i"]          # pero la nominal sube: 6.79 % → 6.87 %
    assert round(100 * a["i"], 2) == 6.79 and round(100 * b["i"], 2) == 6.87


def test_macronia_base_matches_sheet():
    """Escenario base de la hoja ampliada (columna W), con su calibración completa."""
    ref = load_preset("macronia_expanded")["reference"][0]
    res = solve_preset("macronia_expanded")
    assert res["model"] == "expanded"
    for key, expected in ref["expected"].items():
        assert res[key] == pytest.approx(expected, abs=ref["tolerance"]), key


def test_extensions_rejected_in_closed_and_fixed():
    p = params_from_preset("fixed_er").with_(phi_Icyc=0.3)
    with pytest.raises(NotImplementedError):
        solve(p, {}, "fixed")


def test_fixed_mode_ignores_taylor_rule():
    p = params_from_preset("fixed_er")
    base = solve(p, {"gp": 0.01}, "fixed")
    other = solve(p.with_(beta_pi=3.0, beta_gap=2.0, beta_efp=5.0), {"gp": 0.01, "r_disc": 0.02},
                  "fixed")
    assert other["gap"] == pytest.approx(base["gap"], abs=1e-15)


def test_fixed_mode_external_inflation_is_neutral():
    """D-06: con tipo nominal fijo, π^EXT no tiene efectos reales; solo desplaza π e i."""
    a = solve_preset("fixed_er")
    b = solve_preset("fixed_er", {"pi_ext_gap": 0.01})
    for k in ("gap", "r", "q", "Y", "X", "IM"):
        assert b[k] == pytest.approx(a[k], abs=1e-15), k
    assert b["pi"] - a["pi"] == pytest.approx(0.01)
    assert b["i"] - a["i"] == pytest.approx(0.01)
