"""Etapa 5 — PIB potencial (sección 5): vías A, B y C, datos y CLI."""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from engine.model.expanded import solve_open_expanded
from engine.model.params import Shocks, params_from_preset
from engine.model.solver import solve
from engine.potential import filters
from engine.potential.api import run
from engine.potential.data import (contiguous, dataset_from_request, list_datasets, load_dataset,
                                   parse_csv)
from engine.potential.inversion import invert_model
from engine.potential.production_function import perpetual_inventory, production_function
from engine.tools import make_synthetic

ROOT = Path(__file__).resolve().parents[1]
SYN_Q = "samples/synthetic_bolivia_like"
SYN_A = "samples/synthetic_bolivia_like_annual"


# --------------------------------------------------------------------------- datos

def test_synthetic_files_reproducible():
    per, cols = make_synthetic.generate()
    ds = load_dataset(SYN_Q)
    assert ds.periods == per and ds.synthetic and ds.frequency == "trimestral"
    for k in make_synthetic.COLUMNS:
        np.testing.assert_allclose(ds.columns[k], cols[k], rtol=1e-9, atol=1e-12)
    years, acols = make_synthetic.annualize(per, cols)
    da = load_dataset(SYN_A)
    assert da.periods == years and da.frequency == "anual" and da.per_year == 1
    np.testing.assert_allclose(da.columns["Y"], acols["Y"], rtol=1e-9)


def test_metadata_and_breaks():
    ds = load_dataset(SYN_Q)
    assert ds.breaks() == [2011.75, 2026.5]
    assert "SINTÉTICA" in ds.meta["titulo"]
    assert set(list_datasets()) >= {SYN_Q, SYN_A}


@pytest.mark.parametrize("bad", ["../engine/cli", "samples/../../etc/passwd", "otro/x",
                                 "samples/no_existe", "", None, 3])
def test_dataset_id_validation(bad):
    with pytest.raises(KeyError):
        load_dataset(bad)


@pytest.mark.parametrize("text, msg", [
    ("periodo,Y\n2000,1\n2002,2\n", "consecutivos"),
    ("periodo,Y\n2000,1\n2000Q2,2\n", "Mezcla"),
    ("# frecuencia: anual\nperiodo,Y\n2000Q1,1\n2000Q2,2\n", "declara"),
    ("fecha_x,Y\n2000,1\n2001,2\n", "periodo"),
    ("periodo,Y\n20X0,1\n", "Periodo no válido"),
])
def test_csv_errors(text, msg):
    with pytest.raises(ValueError, match=msg):
        parse_csv(text)


def test_contiguous_trims_and_rejects_holes():
    y = np.array([np.nan, 1.0, 2.0, 3.0, np.nan])
    assert contiguous(y) == slice(1, 4)
    with pytest.raises(ValueError, match="huecos"):
        contiguous(np.array([1.0, np.nan, 3.0]))


def test_inline_series():
    ds = dataset_from_request({"series": {"periodo": ["2000", "2001", "2002"],
                                          "Y": [1.0, None, 3.0]}, "meta": {"sintetico": "no"}})
    assert ds.frequency == "anual" and not ds.synthetic and math.isnan(ds.columns["Y"][1])


# --------------------------------------------------------------------------- filtros

@pytest.mark.parametrize("lam", [0.0, 6.25, 100.0, 1600.0, 129600.0])
def test_hp_matches_statsmodels(lam):
    from statsmodels.tsa.filters.hp_filter import hpfilter
    y = np.log(load_dataset(SYN_Q).columns["Y"])
    _, trend = hpfilter(y, lamb=lam)
    np.testing.assert_allclose(filters.hp_trend(y, lam), trend, rtol=1e-10, atol=1e-10)


def test_hp_keeps_linear_series():
    x = 3.0 + 0.01 * np.arange(40)
    np.testing.assert_allclose(filters.hp_trend(x, 1600), x, atol=1e-9)


@pytest.mark.parametrize("kind", ["linear", "loglinear"])
@pytest.mark.parametrize("break_type", ["none", "level", "slope", "both"])
def test_trend_recovers_exact_trend_with_breaks(kind, break_type):
    t = 2000 + np.arange(60) / 4
    b = 2008.0
    z = 2.0 + 0.01 * (t - t[0])
    if break_type in ("level", "both"):
        z = z + 0.05 * (t >= b)
    if break_type in ("slope", "both"):
        z = z + 0.02 * (t - b) * (t >= b)
    y = np.exp(z) if kind == "loglinear" else z
    r = filters.trend(y, t, kind, [b], break_type)
    np.testing.assert_allclose(r["gap"], 0.0, atol=1e-10)


def test_break_flags_window():
    t = 2000 + np.arange(20) / 4
    f = filters.break_flags(t, [2002.0], window_years=1.0)
    assert f.sum() == 7 and f[t == 2002.0].all()


# --------------------------------------------------------------------------- función de producción

def test_perpetual_inventory_steady_state():
    g, d = 0.03, 0.05
    inv = 10.0 * (1 + g) ** np.arange(30)
    K = perpetual_inventory(inv, d, 1)
    np.testing.assert_allclose(K / inv, 1 / (g + d), rtol=1e-9)   # K/I = 1/(g+δ)
    Kq = perpetual_inventory(inv, d, 4)                       # δ trimestral equivalente
    assert Kq[0] == pytest.approx(10.0 / (g + 1 - 0.95 ** 0.25))


def test_production_function_exact_when_trends_are_smooth():
    n, a = 50, 0.35
    lnA = 0.5 + 0.004 * np.arange(n)
    L = np.exp(7.0 + 0.006 * np.arange(n))
    K = np.exp(9.0 + 0.01 * np.arange(n))
    Y = np.exp(lnA) * K ** a * L ** (1 - a)
    r = production_function(Y, L, a, 1600, K=K, per_year=4)
    np.testing.assert_allclose(r["gap"], 0.0, atol=1e-9)
    c = r["growth_contrib"]
    np.testing.assert_allclose(np.array(c["tfp"]) + c["capital"] + c["labor"], c["total"], atol=1e-12)


def test_production_function_requires_capital_or_investment():
    with pytest.raises(ValueError, match="capital"):
        production_function(np.ones(10), np.ones(10), 0.3, 100)


# --------------------------------------------------------------------------- vía C (API)

def test_route_c_synthetic_accuracy():
    r = run({"route": "C", "dataset": SYN_Q})
    acc = r["accuracy"]
    assert set(r["methods"]) == {"hp", "linear", "loglinear", "production", "kalman"}
    assert acc["kalman"]["corr_gap"] > 0.95 and acc["kalman"]["rmse_gap"] < 0.006
    assert acc["hp"]["corr_gap"] > 0.7 and acc["production"]["corr_gap"] > 0.7
    k = r["methods"]["kalman"]["estimates"]
    assert 0.2 < k["kappa"] < 0.45                            # verdad: 0,3
    codes = [n["code"] for n in r["notices"]]
    assert codes[0] == "synthetic_data" and "break_bias" in codes
    m = r["methods"]["hp"]
    assert m["to_params"]["Y_P"] == pytest.approx(4 * m["Y_P_last"])   # D-21: nivel anual
    assert r["hp_lambda"] == 1600.0 and len(r["hp_sensitivity"]["lambda"]) == 5
    json.dumps(r, allow_nan=False)


def test_route_c_annual_and_window():
    r = run({"route": "C", "dataset": SYN_A, "methods": ["hp", "loglinear"], "start": "2000",
             "end": "2020", "trend_breaks": "slope"})
    assert r["hp_lambda"] == 100.0 and r["periods"][0] == "2000" and r["periods"][-1] == "2020"
    assert r["methods"]["hp"]["to_params"]["Y_P"] == pytest.approx(r["methods"]["hp"]["Y_P_last"])


def test_route_c_method_error_is_local():
    r = run({"route": "C", "series": {"periodo": [str(y) for y in range(2000, 2012)],
                                      "Y": [100 * 1.03 ** k for k in range(12)]},
             "methods": ["hp", "production"]})
    assert "gap" in r["methods"]["hp"] and "error" in r["methods"]["production"]


def test_kalman_without_inflation():
    from engine.potential.kalman import kalman_potential
    Y = load_dataset(SYN_A).columns["Y"]
    r = kalman_potential(Y, 100.0, None)
    assert not r["phillips"] and any(n["code"] == "kalman_no_phillips" for n in r["notices"])


# --------------------------------------------------------------------------- vía B

CASES_B = [
    ("paper_open", "flexible", {}, dict(ln_tt=-0.04, efp=0.04, gp=0.01, ss=0.005, pie_gap=0.01,
                                         r_disc=-0.005, tp=0.003)),
    ("paper_closed", "closed", {}, dict(gp=0.01, r_disc=-0.01, ss=0.003, pie_gap=0.004, tp=0.002)),
    ("fixed_er", "fixed", {}, dict(gp=0.01, efp=0.012, ln_tt=0.02, pi_ext_gap=0.01, ss=0.002)),
    ("macronia_expanded", "flexible", {"rho_smooth": 0.5},
     dict(gp=0.01, efp=0.02, ln_tt=-0.03, dd_c=0.01, dd_i=-0.005, ss=0.004, pie_gap=0.003)),
]


@pytest.mark.parametrize("pid, mode, over, shocks", CASES_B)
def test_inversion_recovers_model_potential(pid, mode, over, shocks):
    """Si los datos los genera el propio modelo, las tres vías dan el gap y el Y^P exactos."""
    p = params_from_preset(pid, **over)
    s = Shocks(**shocks)
    res = solve_open_expanded(p, s, 0.08) if over else solve(p, s, mode)
    obs = {"Y": res["Y"], "pi": res["pi"], "i": res["i"], "pi_e": res["pi_e"],
           "efp": s.efp_total, "ln_tt": s.ln_tt_total}
    obs.update({k: shocks[k] for k in ("ss", "gp", "tp", "r_disc", "dd_c", "dd_i") if k in shocks})
    if mode == "fixed":
        obs["pi_ext"] = p.pi_ext + s.pi_ext_gap
    if over:
        obs["i_prev"] = 0.08
    b = invert_model(p, mode, obs)
    for key, est in b["estimates"].items():
        if mode == "fixed" and key == "taylor":
            assert est is None and "fijo" in b["notes"]["taylor"]
            continue
        assert est["gap"] == pytest.approx(res["gap"], abs=1e-12), key
        assert est["Y_P"] == pytest.approx(p.Y_P, rel=1e-12), key
    assert b["summary"]["gap_range"] < 1e-12 and not b["notices"]


def test_inversion_flags_inconsistent_data():
    p = params_from_preset("paper_open")
    b = invert_model(p, "flexible", {"Y": 18.5, "pi": 0.06, "i": 0.03})
    assert b["notices"][0]["code"] == "inversion_dispersion"
    assert b["notices"][0]["severity"] == "warning" and b["summary"]["outlier"]


def test_inversion_input_validation():
    p = params_from_preset("paper_open")
    with pytest.raises(KeyError):
        invert_model(p, "flexible", {"Y": 1, "pi": 0, "i": 0, "foo": 1})
    with pytest.raises(ValueError, match="Faltan"):
        invert_model(p, "flexible", {"Y": 1})


def test_route_b_from_dataset_annualizes():
    r = run({"route": "B", "preset": "paper_open", "dataset": SYN_Q, "period": "2024q4"})
    assert r["observed"]["i_prev"] == pytest.approx(load_dataset(SYN_Q).columns["i"][-9])   # 2024Q3 (la serie acaba en 2026Q3)
    assert r["to_params"]["Y_P"] == pytest.approx(4 * r["Y_P"])
    assert r["source"]["synthetic"]


# --------------------------------------------------------------------------- vía A

@pytest.mark.parametrize("pid", ["paper_open", "paper_closed", "fixed_er"])
def test_structural_matches_preset(pid):
    r = run({"route": "A", "preset": pid})
    assert r["Y_P"] == pytest.approx(params_from_preset(pid).Y_P, rel=1e-9)
    for name, sw in r["sweeps"].items():
        assert sw["values"][0] <= sw["base"] <= sw["values"][-1], name


def test_structural_constant_returns_in_labor():
    """Con K endógeno y rendimientos constantes, Y^SS es proporcional a L (elasticidad 1)."""
    r = run({"route": "A", "preset": "paper_open"})
    assert r["elasticities"]["L"] == pytest.approx(1.0, abs=1e-5)
    r2 = run({"route": "A", "preset": "paper_open", "deep": {"L": 290.0}})
    assert r2["Y_P"] == pytest.approx(2 * r["Y_P"], rel=1e-9)
    with pytest.raises(KeyError):
        run({"route": "A", "preset": "paper_open", "deep": {"foo": 1}})


# --------------------------------------------------------------------------- CLI

def _cli(payload: str):
    p = subprocess.run([sys.executable, "-I", "-m", "engine.cli", "potential"], input=payload,
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    return p.returncode, json.loads(p.stdout)


def test_cli_potential_ok_and_errors():
    code, out = _cli('{"route": "A", "preset": "paper_closed"}')
    assert code == 0 and out["ok"] and out["result"]["Y_P"] == pytest.approx(16.787018743968105)
    for bad in ('{"route": "Z"}', '[1, 2]', '{"route": "C", "dataset": "../../etc/passwd"}',
                'no es json'):
        code, out = _cli(bad)
        assert code == 1 and not out["ok"] and str(ROOT) not in out["error"]
