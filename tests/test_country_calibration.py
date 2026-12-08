"""Etapa 13.4 (D-31): calibración de cualquier país y presets dinámicos."""
import json
import shutil
from pathlib import Path

import pytest

from engine.countries import registry
from engine.countries.calibrate import (calibrate_country, calibrate_files, calibrate_saved,
                                        calibration_dataset, calibration_text, preset_id_for)
from engine.model.params import load_preset, params_from_preset, preset_ids
from engine.model.solver import solve, solve_preset
from engine.potential.data import parse_csv

FIX = Path(__file__).resolve().parent / "fixtures" / "countries"
META = json.loads((FIX / "BOL" / "country.json").read_text(encoding="utf-8"))
ANUAL = (FIX / "BOL" / "anual.csv").read_text(encoding="utf-8")


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "countries"
    shutil.copytree(FIX, r)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(r))
    return r


def drop_columns(text, names):
    lines = text.splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith("periodo,"))
    hdr = lines[k].split(",")
    keep = [j for j, h in enumerate(hdr) if h not in names]
    out = lines[:k] + [",".join(r.split(",")[j] for j in keep) for r in lines[k:]]
    return "\n".join(out) + "\n"


def other_country(text=ANUAL, **meta):
    m = {**META, "iso3": "TST", "name": "Testlandia", **meta}
    return m, parse_csv(text, "countries/TST/anual")


def test_bolivia_preset_lives_in_its_package():
    assert "bolivia" in preset_ids()
    p = load_preset("bolivia")
    assert p["country"] == {"iso3": "BOL", "name": "Bolivia", "units": "millones de Bs de 2017",
                            "S_nominal": 12.5}
    assert not (Path(__file__).resolve().parents[1] / "engine/calibrations/bolivia.json").exists()


def test_generic_method_equals_bolivia_numbers():
    """Sin los textos de Bolivia, el método común da exactamente los mismos valores (D-25)."""
    meta, ds = other_country()
    preset, rep = calibrate_country(meta, ds)
    ref = load_preset("bolivia")
    assert preset["id"] == "country_tst" and preset["mode"] == "flexible"
    assert preset["data"]["estimation_sample"] == ref["data"]["estimation_sample"] == [1991, 2024]
    assert preset["data"]["long_run_sample"] == ref["data"]["long_run_sample"] == [2010, 2024]
    for k, e in ref["params"].items():
        assert preset["params"][k]["value"] == e["value"], k
        assert preset["params"][k]["status"] == e["status"], k
    assert "warnings" not in rep


def test_missing_series_fall_back_to_paper_with_reason():
    meta, ds = other_country(drop_columns(ANUAL, {"q", "i", "L", "delta_pwt", "C"}),
                             alpha_suggested=None)
    meta.pop("alpha_suggested")
    ds.meta.pop("alpha_sugerido")
    preset, rep = calibrate_country(meta, ds)
    P = preset["params"]
    for k in ("eta_x", "eta_im", "im_cyc", "sigma_cyc"):
        assert P[k]["status"] == "paper" and "sin datos suficientes" in P[k]["source"], k
    assert P["r_bar"]["value"] == 0.02 and P["r_bar"]["status"] == "paper"
    assert P["delta"]["value"] == 0.05 and P["L"]["status"] == "paper"
    assert P["alpha"]["value"] == 0.3
    assert any("no se pudieron estimar" in w for w in rep["warnings"])
    r = solve(params_from_dict(preset), None, "flexible")      # el preset se resuelve
    assert r["Y"] == pytest.approx(P["Y_P"]["value"])


def params_from_dict(preset):
    from engine.model.params import PARAM_NAMES, Params
    return Params(**{k: e["value"] for k, e in preset["params"].items() if k in PARAM_NAMES})


def test_fixed_regime_gives_fixed_mode():
    meta, ds = other_country(regime={"current": "fixed"})
    assert calibrate_country(meta, ds)[0]["mode"] == "fixed"


def test_calibration_needs_observed_annual_series():
    files = {"anual_con_proyecciones.csv": (FIX / "BOL" / "anual_con_proyecciones.csv")
             .read_text(encoding="utf-8"), "trimestral.csv": "periodo,Y\n2000Q1,1\n2000Q2,2\n"}
    with pytest.raises(ValueError, match="sin proyecciones"):
        calibration_dataset({**META, "default_dataset": "trimestral"}, files)
    files["anual.csv"] = ANUAL
    ds = calibration_dataset({**META, "default_dataset": "anual_con_proyecciones"}, files)
    assert ds.id.endswith("/anual")


def test_country_presets_dynamic(root):
    files = {"anual.csv": ANUAL}
    meta = {**{k: v for k, v in META.items()}, "iso3": "TST", "name": "Testlandia"}
    registry.write_country("TST", meta, files)
    assert "country_tst" not in preset_ids()
    preset = calibrate_saved("TST")
    assert preset["id"] == "country_tst" == preset_id_for("TST")
    assert "country_tst" in preset_ids()
    assert solve_preset("country_tst")["Y"] == pytest.approx(preset["params"]["Y_P"]["value"])
    from engine.export.common import clean_request
    assert clean_request({"preset_id": "country_tst"})["preset"]["id"] == "country_tst"
    assert registry.delete_calibration("TST") and "country_tst" not in preset_ids()
    with pytest.raises(KeyError):
        load_preset("country_tst")
    calibrate_saved("TST")
    registry.delete_country("TST")                            # borrar el país quita su preset
    assert "country_tst" not in preset_ids()


def test_country_preset_cannot_shadow_paper_preset(root):
    bad = json.loads((root / "BOL" / "calibration.json").read_text(encoding="utf-8"))
    bad["id"] = "paper_open"
    registry.write_calibration("BOL", json.dumps(bad))
    assert load_preset("paper_open")["label"] != bad["label"]
    assert preset_ids().count("paper_open") == 1 and "bolivia" not in preset_ids()


def test_delete_bolivia_removes_its_preset(root):
    registry.delete_country("BOL")
    assert "bolivia" not in preset_ids()
    assert {"paper_open", "paper_closed", "fixed_er", "macronia_expanded"} <= set(preset_ids())


def test_bolivia_recalibration_keeps_its_texts(root):
    before = (root / "BOL" / "calibration.json").read_text(encoding="utf-8")
    calibrate_saved("BOL")
    assert (root / "BOL" / "calibration.json").read_text(encoding="utf-8") == before


def test_calibrate_files_and_validator(root):
    from engine.countries.validate import validate_package
    meta = {**META, "iso3": "TST", "name": "Testlandia"}
    files = {"anual.csv": drop_columns(ANUAL, {"q"})}
    preset, _ = calibrate_files(meta, files)
    rep = validate_package(meta, files, preset=preset)
    assert rep["ok"] and "no_calibration" not in {i["code"] for i in rep["items"]}
    assert json.loads(calibration_text(preset))["id"] == "country_tst"


# --------------------------------------------------------------------------- D-32: r̄
def add_column(text, name, fn):
    """Añade una columna calculada a partir de otras (solo para pruebas: no son datos reales)."""
    lines = text.splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith("periodo,"))
    hdr = lines[k].split(",")
    out = lines[:k] + [lines[k] + f",{name}"]
    for ln in lines[k + 1:]:
        row = dict(zip(hdr, ln.split(",")))
        v = fn(row)
        out.append(ln + "," + ("" if v is None else repr(v)))
    return "\n".join(out) + "\n"


def real_mean(ds, column, years):
    import numpy as np
    yrs = np.array([int(p) for p in ds.periods])
    sel = (yrs >= years[0]) & (yrs <= years[1])
    return float(np.nanmean((ds.columns[column] - ds.columns["pi"])[sel]))


def num(row, k):
    return float(row[k]) if row.get(k) not in (None, "") else None


def with_policy(first_year=1990):
    """Bolivia con una tasa de política FICTICIA (pasiva + 1 p.p.) desde first_year."""
    return add_column(ANUAL, "i_pol", lambda r: (num(r, "i_pasiva") + 0.01)
                      if int(r["periodo"]) >= first_year and num(r, "i_pasiva") is not None
                      else None)


def test_rbar_without_field_is_lending():
    meta, ds = other_country()
    pre, rep = calibrate_country(meta, ds)
    assert rep["r_bar_source"] == {"requested": "lending", "used": "lending", "series": "lending"}
    assert pre["params"]["r_bar"]["value"] == pytest.approx(real_mean(ds, "i", (2006, 2025)))
    assert "tasa activa real (i − π), WDI" in pre["params"]["r_bar"]["source"]
    assert set(rep["r_bar_options"]) == {"policy", "deposit", "lending", "implied"}
    assert rep["r_bar_options"]["policy"]["n"] == 0                 # Bolivia: sin BIS


def test_rbar_auto_prefers_policy_then_deposit():
    meta, ds = other_country(r_bar_source="auto")
    pre, rep = calibrate_country(meta, ds)
    assert rep["r_bar_source"]["used"] == "deposit"                 # sin i_pol: la pasiva
    assert pre["params"]["r_bar"]["value"] == pytest.approx(real_mean(ds, "i_pasiva", (2006, 2025)))
    meta, ds = other_country(with_policy(), r_bar_source="auto")
    pre, rep = calibrate_country(meta, ds)
    assert rep["r_bar_source"] == {"requested": "auto", "used": "policy", "series": "policy"}
    assert pre["params"]["r_bar"]["value"] == pytest.approx(real_mean(ds, "i_pol", (2006, 2025)))
    assert "tasa de política monetaria (BIS)" in pre["params"]["phi_Ir"]["source"] \
        or pre["params"]["phi_Ir"]["status"] == "estimated"
    assert not any("pedida" in w for w in rep.get("warnings", []))
    meta, ds = other_country(with_policy(2021), r_bar_source="auto")   # 5 años < 8
    _, rep = calibrate_country(meta, ds)
    assert rep["r_bar_source"]["used"] == "deposit"


def test_rbar_series_feeds_investment_regression():
    meta, ds = other_country(r_bar_source="deposit")
    _, rep_d = calibrate_country(meta, ds)
    meta, ds = other_country(r_bar_source="lending")
    _, rep_l = calibrate_country(meta, ds)
    assert rep_d["inversion"]["r"]["coef"] != pytest.approx(rep_l["inversion"]["r"]["coef"])


def test_rbar_implied_matches_observed_psi():
    meta, ds = other_country(r_bar_source="implied")
    pre, rep = calibrate_country(meta, ds)
    P = pre["params"]
    assert rep["steady_state_psi"] == pytest.approx(P["psi"]["value"], rel=1e-9)
    assert P["r_bar"]["value"] == pytest.approx(rep["r_bar_for_data_psi"])
    assert rep["r_bar_source"]["series"] == "deposit"                 # regresión: la de auto
    for k, o in rep["r_bar_options"].items():                        # ψ de cada opción (ec. 45)
        if o["value"] is not None:
            a, t, d = P["alpha"]["value"], P["tau"]["value"], P["delta"]["value"]
            assert o["psi_ss"] == pytest.approx(a * (1 - t) * d / (o["value"] + d))


def test_rbar_manual_and_missing_series():
    meta, ds = other_country(r_bar_source="manual", r_bar_manual=0.025)
    pre, _ = calibrate_country(meta, ds)
    assert pre["params"]["r_bar"]["value"] == 0.025
    assert pre["params"]["r_bar"]["status"] == "assumed"
    meta, ds = other_country(r_bar_source="policy")                  # Bolivia no tiene i_pol
    pre, rep = calibrate_country(meta, ds)
    assert pre["params"]["r_bar"]["value"] == 0.02 and pre["params"]["r_bar"]["status"] == "paper"
    assert any("tasa de política" in w and "pedida" in w for w in rep["warnings"])
    meta, ds = other_country(drop_columns(ANUAL, {"i", "i_pasiva"}), r_bar_source="auto")
    pre, rep = calibrate_country(meta, ds)
    assert pre["params"]["r_bar"]["value"] == 0.02
    assert any("ninguna tasa" in w for w in rep["warnings"])


@pytest.mark.parametrize("meta, msg", [
    ({"r_bar_source": "media"}, "r_bar_source"),
    ({"r_bar_source": "manual"}, "r_bar_manual"),
    ({"r_bar_source": "manual", "r_bar_manual": 2.0}, "entre"),
])
def test_rbar_fields_checked(meta, msg):
    errs = registry.check_country_meta({**META, **meta})
    assert any(msg in e for e in errs)
    assert not registry.check_country_meta({**META, "r_bar_source": "auto"})


# --------------------------------------------------------------------------- D-32: vía B
def _route_b(dataset, period="2024", **kw):
    from engine.potential.api import run
    return run({"route": "B", "preset": "paper_open", "dataset": dataset, "period": period, **kw})


def test_route_b_uses_country_rate_series(root):
    ds = parse_csv(ANUAL, "countries/BOL/anual")
    k = ds.periods.index("2024")
    r = _route_b("countries/BOL/anual")                              # Bolivia: la activa (D-25)
    assert r["observed"]["i"] == ds.columns["i"][k] and r["i_series"]["series"] == "lending"
    assert not any(n["code"].startswith("i_series") for n in r["notices"])
    registry.update_country_meta("BOL", {"r_bar_source": "deposit"})
    r = _route_b("countries/BOL/anual")
    assert r["observed"]["i"] == ds.columns["i_pasiva"][k]
    assert r["observed"]["i_prev"] == ds.columns["i_pasiva"][k - 1]
    assert any(n["code"] == "i_series" for n in r["notices"])
    registry.update_country_meta("BOL", {"r_bar_source": "implied"})   # implícita: la de auto
    assert _route_b("countries/BOL/anual")["i_series"]["series"] == "deposit"
    r = _route_b("countries/BOL/anual", observed={"i": 0.07})        # a mano: manda el usuario
    assert r["observed"]["i"] == 0.07 and "i_series" not in r


def test_route_b_falls_back_when_period_missing(root):
    text = add_column(ANUAL, "i_pol", lambda r: None if r["periodo"] == "2024" or
                      num(r, "i_pasiva") is None else num(r, "i_pasiva") + 0.01)
    meta = {**META, "iso3": "TST", "name": "Testlandia", "r_bar_source": "policy"}
    registry.write_country("TST", meta, {"anual.csv": text})
    r = _route_b("countries/TST/anual")
    assert r["i_series"]["series"] == "deposit" and r["i_series"]["preferred"] == "policy"
    assert any(n["code"] == "i_series_fallback" for n in r["notices"])
    r = _route_b("countries/TST/anual", period="2023")
    assert r["i_series"]["series"] == "policy"


def test_route_b_synthetic_unchanged():
    r = _route_b("samples/synthetic_bolivia_like", period="2024Q4")
    assert r["i_series"]["series"] == "lending" and not any(
        n["code"].startswith("i_series") for n in r["notices"])
