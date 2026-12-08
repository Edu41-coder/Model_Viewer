"""Etapa 6 — datos de Bolivia: los CSV del paquete de país BOL (D-31) se reconstruyen exactamente
a partir de la descarga congelada (tests/fixtures/bolivia_raw/<fecha>/) y son coherentes entre
fuentes. El paquete que se lee es la copia congelada de tests/fixtures/countries (conftest.py)."""
import hashlib
import json
import math

import numpy as np
import pytest

from engine.countries import registry
from engine.potential.api import run
from engine.potential.data import load_dataset
from engine.tools import fetch_bolivia as fb

ANNUAL, PROJ, QUART = "countries/BOL/anual", "countries/BOL/anual_con_proyecciones", \
    "countries/BOL/trimestral"


@pytest.fixture(scope="module")
def raw():
    return fb.latest_raw(fb.RAW_FROZEN)


def test_raw_files_match_manifest(raw):
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    assert len(man["files"]) == len(fb.WB_INDICATORS) + len(fb.IMF_INDICATORS) + 2
    for f in man["files"]:
        data = (raw / f["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == f["sha256"], f["file"]


def test_csv_reproducible_from_raw(raw):
    d = registry.country_dir(fb.ISO3)
    for name, fn in fb.OUTPUTS.items():
        assert (d / name).read_text(encoding="utf-8") == fn(raw), name
    assert registry.read_country(fb.ISO3) == fb.country_meta(raw)
    assert fb.build(check=True, raw=raw) == 0


def test_world_bank_and_ine_share_base_2017(raw):
    """El PIB anual del WDI coincide con la suma de los trimestres del INE (año de ref. 2017)."""
    wb = fb.read_wb(raw, "NY.GDP.MKTP.KN")
    per, val = fb.read_ine_quarterly(raw)
    for year in range(2017, 2025):
        q = [v for p, v in zip(per, val) if p.startswith(str(year))]
        assert len(q) == 4
        assert sum(q) * 1e6 == pytest.approx(wb[year], rel=2e-3), year


def test_annual_metadata_and_columns():
    ds = load_dataset(ANNUAL)
    assert not ds.synthetic and ds.frequency == "anual"
    assert ds.breaks() == [2012.0, 2026.0]
    assert ds.meta["inicio_sugerido"].startswith("1990")
    assert 0.4 < float(ds.meta["alpha_sugerido"].split()[0]) < 0.6
    assert ds.periods[0] == "1960" and ds.periods[-1] == "2025"
    assert np.all(ds.columns["Y"] > 0) and np.all(ds.columns["Y_proyeccion"] == 0)
    k = ds.periods.index("2017")
    assert ds.columns["Y"][k] == pytest.approx(317358.6, rel=1e-6)


def test_projections_only_extend():
    a, p = load_dataset(ANNUAL), load_dataset(PROJ)
    n = len(a.periods)
    assert p.periods[:n] == a.periods
    np.testing.assert_array_equal(p.columns["Y"][:n], a.columns["Y"])
    assert np.all(p.columns["Y_proyeccion"][n:] == 1) and p.periods[-1] == "2031"
    assert "NO son datos observados" in p.meta["proyecciones"]


def test_capital_perpetual_inventory():
    ds = load_dataset(ANNUAL)
    K, I, d = ds.columns["K"], ds.columns["I"], ds.columns["delta_pwt"]
    last_d = d[np.isfinite(d)][-1]
    for t in range(len(K) - 1):
        if np.isfinite(K[t + 1]):
            dt = d[t] if np.isfinite(d[t]) else last_d
            assert K[t + 1] == pytest.approx((1 - dt) * K[t] + I[t], rel=1e-8)
    assert np.isfinite(K[-1])                            # K de 2025 (usa la FBKF de 2024)


def test_employment_definition():
    ds = load_dataset(ANNUAL)
    L, u = ds.columns["L"], ds.columns["u"]
    ok = np.isfinite(L)
    assert ds.periods[int(np.argmax(ok))] == "1991"
    assert np.all((u[ok] > 0) & (u[ok] < 0.15))


def test_quarterly_seasonal_adjustment():
    ds = load_dataset(QUART)
    assert ds.frequency == "trimestral" and ds.periods[0] == "2017Q1"
    y, ynsa = ds.columns["Y"], ds.columns["Y_nsa"]
    for k in range(0, len(y) - 3, 4):                     # años completos
        assert y[k:k + 4].sum() == pytest.approx(ynsa[k:k + 4].sum(), rel=0.015)
    # el patrón estacional desaparece: crecimiento medio por trimestre (sin 2020–2021)
    def seasonal_range(x):
        g = np.diff(np.log(x))
        q = [p[-1] for p in ds.periods[1:]]
        keep = [not p.startswith(("2020", "2021")) for p in ds.periods[1:]]
        means = [np.mean([gi for gi, qi, k in zip(g, q, keep) if qi == c and k]) for c in "1234"]
        return max(means) - min(means)
    assert seasonal_range(ynsa) > 0.1 and seasonal_range(y) < 0.02


@pytest.mark.parametrize("dataset", [ANNUAL, PROJ, QUART])
def test_route_c_runs_on_bolivia(dataset):
    r = run({"route": "C", "dataset": dataset, "methods": ["hp", "loglinear", "production"],
             "alpha": 0.489})
    assert "gap" in r["methods"]["hp"] and "truth" not in r
    if dataset == QUART:
        assert "error" in r["methods"]["production"]     # sin empleo trimestral
    else:
        assert r["periods"][0] == "1990"                 # inicio sugerido
        assert r["methods"]["production"]["last_period"] == "2025"
        assert any(n["code"] == "suggested_start" for n in r["notices"])
    assert not any(n["code"] == "synthetic_data" for n in r["notices"])
    for m in r["methods"].values():
        if "gap" in m:
            assert math.isfinite(m["Y_P_last"]) and abs(m["gap_last"]) < 0.25


def test_kalman_without_phillips_by_default_for_bolivia():
    """La cabecera de Bolivia fija kalman_phillips: no (D-25); la petición puede anularlo."""
    r = run({"route": "C", "dataset": ANNUAL, "methods": ["kalman"]})
    assert not r["methods"]["kalman"]["phillips"]
    r2 = run({"route": "C", "dataset": ANNUAL, "methods": ["kalman"], "kalman_phillips": True})
    assert r2["methods"]["kalman"]["phillips"]
    syn = run({"route": "C", "dataset": "samples/synthetic_bolivia_like_annual",
               "methods": ["kalman"]})
    assert syn["methods"]["kalman"]["phillips"]          # sin la clave: con Phillips


def test_production_alpha_defaults_to_suggested():
    """Sin "alpha" en la petición, la función de producción usa "alpha_sugerido" del CSV
    (error 24 del registro: antes usaba 0,3 mientras la interfaz mostraba 0,489)."""
    base = {"route": "C", "dataset": ANNUAL, "methods": ["production"]}
    alpha = float(load_dataset(ANNUAL).meta["alpha_sugerido"].split()[0])
    implicit = run(base)["methods"]["production"]["Y_P_last"]
    explicit = run({**base, "alpha": alpha})["methods"]["production"]["Y_P_last"]
    assert implicit == pytest.approx(explicit, rel=1e-12)
    assert run({**base, "alpha": 0.3})["methods"]["production"]["Y_P_last"] != pytest.approx(implicit)


def test_kalman_cycle_persistence_is_bounded():
    """D-26: φ1+φ2 ≤ 0,95 y bandas finitas en Bolivia (antes, raíz unitaria y bandas ~1e24)."""
    k = run({"route": "C", "dataset": ANNUAL, "methods": ["kalman"]})["methods"]["kalman"]
    e = k["estimates"]
    assert e["phi1"] + e["phi2"] <= 0.95 + 1e-9
    assert max(k["gap_hi"]) < 1.0 and min(k["gap_lo"]) > -1.0
