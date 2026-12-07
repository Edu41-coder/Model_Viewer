"""Preset "bolivia" (D-25): reproducible, coherente y con avisos limpios en el escenario base."""
import json
from pathlib import Path

import pytest

from engine.model.params import load_preset, params_from_preset
from engine.model.solver import solve_preset
from engine.model.steady_state import open_steady_state
from engine.potential.api import run

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {"estimated", "data", "potential", "assumed", "paper", "macronia", "coherent", "default"}


@pytest.fixture(scope="module")
def preset():
    return load_preset("bolivia")


def test_reproducible():
    from engine.tools.calibrate_bolivia import main
    assert main(["--check"]) == 0


def test_schema_and_sources(preset):
    assert preset["mode"] == "flexible" and preset["labor_mode"] == "wage_equalization"
    sym = json.loads((ROOT / "engine/calibrations/symbols.json").read_text(encoding="utf-8"))
    for name, e in preset["params"].items():
        assert set(e) == {"value", "status", "source"} and e["status"] in STATUSES, name
        assert e["source"], name
        assert name in sym["params"], name


def test_long_run_identities(preset):
    v = {k: e["value"] for k, e in preset["params"].items()}
    assert v["c_lr"] + v["psi"] + v["gamma"] + v["nx"] == pytest.approx(1.0, abs=1e-12)
    assert v["im"] == pytest.approx(v["x"] - v["nx"], abs=1e-12)
    assert v["gamma"] == pytest.approx(v["tau"])
    ss = open_steady_state(v["A_N"], v["A_X"], v["P_X"], v["L"], v["alpha"], v["tau"],
                           v["r_bar"], v["delta"])
    assert ss.Y == pytest.approx(v["Y_P"], rel=1e-10) and ss.x == pytest.approx(v["x"], rel=1e-10)
    assert ss.wage_X == pytest.approx(ss.wage_N, rel=1e-10)


def test_y_p_is_median_of_potential_estimates(preset):
    last = preset["estimation"]["potential_last"]
    vals = sorted(last.values())
    assert preset["params"]["Y_P"]["value"] == pytest.approx(vals[1])
    assert set(last) == {"hp", "production", "kalman"}


def test_estimated_signs(preset):
    v = {k: e["value"] for k, e in preset["params"].items()}
    st = {k: e["status"] for k, e in preset["params"].items()}
    assert 0 < v["sigma_cyc"] < 1 and v["im_cyc"] > 0 and v["eta_x"] > 0
    assert v["phi_Ir"] < 0 and v["eta_im"] < 0 and v["eta"] > 0
    for k in ("sigma_cyc", "im_cyc", "eta_x", "phi_Ir"):
        assert st[k] == "estimated", k
    assert st["eta"] == "macronia" and v["eta"] == 5.0          # Phillips plana (D-25)
    assert 0.4 < v["alpha"] < 0.6


def test_base_solution_clean():
    r = solve_preset("bolivia")
    assert r["gap"] == 0.0 and r["notices"] == []
    assert r["Y"] == pytest.approx(params_from_preset("bolivia").Y_P)


def test_route_a_reproduces_y_p():
    r = run({"route": "A", "preset": "bolivia"})
    assert r["Y_P"] == pytest.approx(load_preset("bolivia")["params"]["Y_P"]["value"], rel=1e-10)
    assert r["notices"] == []


def test_route_b_uses_adaptive_expectations():
    r = run({"route": "B", "preset": "bolivia", "dataset": "bolivia/bolivia_anual",
             "period": "2024"})
    assert any(n["code"] == "pi_e_adaptive" for n in r["notices"])
    assert r["observed"]["pi_e"] == pytest.approx(0.02576888005, rel=1e-8)   # π de 2023
