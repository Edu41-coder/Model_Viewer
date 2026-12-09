"""Etapa 13.2 (D-31): validador de paquetes de país con CSV correctos y deliberadamente erróneos."""
import json
from pathlib import Path

import pytest

from engine.countries.validate import validate_package
from engine.model.params import load_preset

BOL = Path(__file__).resolve().parent / "fixtures" / "countries" / "BOL"
META = json.loads((BOL / "country.json").read_text(encoding="utf-8"))
ANUAL = (BOL / "anual.csv").read_text(encoding="utf-8")
TRIM = (BOL / "trimestral.csv").read_text(encoding="utf-8")

HEAD = "# fuente: prueba\n# unidades: millones\n"
SMALL = HEAD + "periodo,Y,pi\n" + "".join(f"{y},{100 * 1.03 ** (y - 2000):.4f},0.04\n"
                                          for y in range(2000, 2025))


def check(files, meta=None, **kw):
    m = dict(META if meta is None else meta)
    if meta is None:
        m["default_dataset"] = next(iter(files)).rsplit(".", 1)[0]
    rep = validate_package(m, files, run_model=kw.pop("run_model", False), **kw)
    json.dumps(rep, allow_nan=False)                     # siempre JSON estricto
    return rep


def codes(rep, level=None):
    return {i["code"] for i in rep["items"] if level is None or i["level"] == level}


def item(rep, code):
    return next(i for i in rep["items"] if i["code"] == code)


def test_bolivia_passes():
    files = {f.name: f.read_text(encoding="utf-8") for f in BOL.glob("*.csv")}
    rep = check(files, meta=META, run_model=True)
    assert rep["ok"] and rep["counts"]["error"] == 0
    # aviso esperado y legítimo: COVID en 2020T2–T3
    # D-36: la trimestral va de 1990 a 2025; ya no es corta (solo queda 2020Q2–Q3)
    assert codes(rep, "warning") == {"growth_outlier"}
    assert all(i["file"] == "trimestral.csv" for i in rep["items"] if i["level"] == "warning")
    assert rep["datasets"]["anual"]["methods"] == {"filtros": True, "production": True,
                                                   "kalman": True, "kalman_phillips": True,
                                                   "route_B": True}
    assert set(rep["model"]["anual"]) == {"hp", "loglinear", "production"}
    assert -0.1 < rep["model"]["anual"]["hp"]["gap_last"] < 0.1


def test_small_valid_file():
    rep = check({"anual.csv": SMALL})
    assert rep["ok"], rep["items"]


# ------------------------------------------------------------------ estructura (bloquean)

@pytest.mark.parametrize("text, code", [
    (HEAD + "periodo;Y\n2000;1,5\n2001;1,6\n", "separator"),
    (HEAD + "periodo,Y\n2000,1,5\n2001,1,6\n", "row_length"),         # coma decimal
    (HEAD + "periodo,PIB\n2000,1\n2001,2\n", "missing_Y"),
    (HEAD + "fecha_x,Y\n2000,1\n2001,2\n", "period_header"),
    (HEAD + "periodo,Y\n2000,1\n2000,2\n2001,3\n", "duplicate_periods"),
    (HEAD + "periodo,Y\n2000,1\n2001,2\n2003,3\n", "missing_periods"),
    (HEAD + "periodo,Y\n2001,1\n2000,2\n2002,3\n", "unordered"),
    (HEAD + "periodo,Y\n2000,1\n2000Q2,2\n2000Q3,3\n", "mixed_frequency"),
    (HEAD + "periodo,Y\n2000,1\n2001,abc\n2002,3\n", "not_a_number"),
    (HEAD + "periodo,Y\n2000,1\n2001,inf\n2002,3\n", "not_a_number"),
    (HEAD + "periodo,Y\n2000,1\n2001,\n2002,3\n", "Y_gaps"),
    (HEAD + "periodo,Y\n2000,1\n2001,-2\n2002,3\n", "Y_nonpositive"),
    (HEAD + "periodo,Y\n2000-01,1\n2001,2\n", "period_format"),
    (HEAD + "periodo,Y,Y\n2000,1,1\n2001,2,2\n", "duplicate_columns"),
    (HEAD + "periodo,Y,1x\n2000,1,1\n2001,2,2\n", "column_name"),
    (HEAD + "periodo,Y\n2000,1\n", "too_few_rows"),
    ("# unidades: m\nperiodo,Y\n2000,1\n2001,2\n", "missing_fuente"),
    ("# fuente: x\nperiodo,Y\n2000,1\n2001,2\n", "missing_unidades"),
    (HEAD + "# frecuencia: trimestral\nperiodo,Y\n2000,1\n2001,2\n", "frequency_mismatch"),
    ("", "empty"),
])
def test_structure_errors_block(text, code):
    rep = check({"anual.csv": text})
    assert not rep["ok"]
    assert code in codes(rep, "error"), rep["items"]


def test_error_points_to_row_and_column():
    rep = check({"anual.csv": HEAD + "periodo,Y,pi\n2000,1,0.1\n2001,2,x5\n2002,3,0.2\n"})
    it = item(rep, "not_a_number")
    assert it["file"] == "anual.csv" and it["column"] == "pi" and it["periods"] == ["2001: 'x5'"]
    assert "hint" in it


def test_bad_country_meta():
    m = {**META, "S_nominal": 0, "regime": {"current": "semi"}, "alpha_suggested": 1.5,
         "breaks": {"anual": ["2012Q1"], "mensual": []}, "default_dataset": "anual"}
    rep = check({"anual.csv": SMALL}, meta=m)
    msgs = " ".join(i["message"] for i in rep["items"] if i["level"] == "error")
    assert "S_nominal" in msgs and "regime.current" in msgs
    assert {"alpha_range", "breaks_format"} <= codes(rep, "error")


def test_bad_file_names_and_default():
    rep = check({"anual.csv": SMALL, "../x.csv": SMALL, "Anual.csv": SMALL})
    assert sum(i["code"] == "file_name" for i in rep["items"]) == 2
    m = {**META, "default_dataset": "trimestral"}
    assert "default_missing" in codes(check({"anual.csv": SMALL}, meta=m), "error")
    assert "no_data" in codes(check({}, meta=META), "error")


# ------------------------------------------------------------------ plausibilidad (avisan)

def _replace_col(text, name, fn):
    lines = text.splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith("periodo,"))
    hdr = lines[k].split(",")
    j = hdr.index(name)
    for i in range(k + 1, len(lines)):
        cells = lines[i].split(",")
        if cells[j]:
            cells[j] = repr(fn(float(cells[j])))
        lines[i] = ",".join(cells)
    return "\n".join(lines) + "\n"


def test_percent_units_warned_not_blocking():
    rep = check({"anual.csv": _replace_col(ANUAL, "pi", lambda v: 100 * v)}, meta=META)
    assert rep["ok"]
    it = item(rep, "percent_units")
    assert it["column"] == "pi" and it["level"] == "warning" and "100" in it["hint"]


def test_unit_break_in_gdp():
    rep = check({"anual.csv": HEAD + "periodo,Y\n" + "".join(
        f"{y},{(100 if y < 2012 else 100000) * 1.03 ** (y - 2000)}\n" for y in range(2000, 2025))},
        run_model=True)
    assert rep["ok"]
    assert item(rep, "growth_outlier")["periods"] == ["2012"]
    assert "gap_large" in codes(rep, "warning")


def test_demand_identity_and_ratios():
    rep = check({"anual.csv": _replace_col(_replace_col(ANUAL, "C", lambda v: 2 * v),
                                           "c_ratio", lambda v: v + 0.1)}, meta=META)
    assert {"demand_identity", "ratio_identity"} <= codes(rep, "warning")


def test_quarterly_annualized_detected():
    files = {"anual.csv": ANUAL, "trimestral.csv": _replace_col(TRIM, "Y", lambda v: 4 * v)}
    it = item(check(files, meta=META), "annual_quarterly")
    assert "anualizada" in it["hint"]
    assert "annual_quarterly" not in codes(check({"anual.csv": ANUAL, "trimestral.csv": TRIM},
                                                 meta=META))


def test_ranges_signs_gaps_unknown_columns():
    text = HEAD + "periodo,Y,L,labsh_pwt,zz\n" + "".join(
        f"{y},{100 + y - 2000},{'' if y == 2010 else (-1 if y == 2005 else 50)},"
        f"{1.2 if y == 2003 else 0.5},1\n" for y in range(2000, 2025))
    rep = check({"anual.csv": text})
    assert rep["ok"]
    assert item(rep, "nonpositive")["periods"] == ["2005"]
    assert item(rep, "out_of_range")["periods"] == ["2003"]
    assert item(rep, "column_gaps")["periods"] == ["2010"]
    assert item(rep, "unknown_column")["column"] == "zz"


def test_short_sample_and_missing_methods():
    text = HEAD + "periodo,Y\n" + "".join(f"{y},{100 + y - 2000}\n" for y in range(2000, 2006))
    rep = check({"anual.csv": text})
    assert rep["ok"]
    assert {"short_sample", "kalman_short"} <= codes(rep, "warning")
    assert {"production_missing", "route_b_missing"} <= codes(rep, "info")
    assert rep["datasets"]["anual"]["methods"]["production"] is False


def test_header_mismatch_with_country():
    m = {**META, "alpha_suggested": 0.35, "breaks": {"anual": ["2012"]}}
    rep = check({"anual.csv": ANUAL}, meta=m)
    assert rep["ok"]
    assert {"header_mismatch", "breaks_mismatch"} <= codes(rep, "warning")


def test_synthetic_flag_warned():
    rep = check({"anual.csv": "# sintetico: si\n" + SMALL})
    assert "synthetic" in codes(rep, "warning")


# ------------------------------------------------------------------ coherencia con el modelo

def test_preset_restrictions_reported():
    rep = check({"anual.csv": SMALL}, run_model=True, preset=load_preset("paper_closed"))
    assert "coherence_nominal" in codes(rep, "warning")      # nota 6 (D-18), modo cerrado
    assert rep["ok"]                                    # avisan, no bloquean (D-09)
    rep = check({"anual.csv": SMALL}, run_model=True, preset=load_preset("bolivia"))
    assert "no_calibration" not in codes(rep)


def test_model_skipped_when_structure_fails():
    rep = check({"anual.csv": HEAD + "periodo,Y\n2000,1\n2000,2\n"}, run_model=True)
    assert rep["model"] == {} and not rep["ok"]


# --------------------------------------------------------------------------- D-33 (c)
def test_seasonality_warning_calibrated_with_bolivia():
    import json
    from pathlib import Path
    from engine.countries.validate import seasonal_test, validate_package
    from engine.potential.data import parse_csv
    fix = Path(__file__).resolve().parent / "fixtures" / "countries" / "BOL"
    meta = json.loads((fix / "country.json").read_text(encoding="utf-8"))
    files = {n: (fix / n).read_text(encoding="utf-8")
             for n in ("anual.csv", "anual_con_proyecciones.csv", "trimestral.csv")}
    ds = parse_csv(files["trimestral.csv"], "x")
    sa, nsa = seasonal_test(ds.periods, ds.columns["Y"]), seasonal_test(ds.periods, ds.columns["Y_nsa"])
    assert sa["p"] > 0.1 and nsa["p"] < 0.01 and nsa["r2"] > 0.3
    rep = validate_package(meta, files, run_model=False)
    assert not any(i["code"] == "seasonal" for i in rep["items"])          # Y ajustada: sin aviso
    swapped = files["trimestral.csv"].replace("periodo,Y,Y_nsa", "periodo,Y_sa,Y")
    rep = validate_package(meta, {**files, "trimestral.csv": swapped}, run_model=False)
    it = [i for i in rep["items"] if i["code"] == "seasonal"]
    assert len(it) == 1 and it[0]["column"] == "Y" and it[0]["level"] == "warning"
    assert "Y_nsa" in it[0]["hint"] and "%" in it[0]["message"]
    assert rep["ok"]                                                         # avisa, no bloquea


def test_seasonality_ignores_short_or_annual_series():
    from engine.countries.validate import seasonal_test
    import numpy as np
    per = [f"2020Q{q}" for q in (1, 2, 3, 4)] * 2
    assert seasonal_test(per, np.arange(1.0, 9.0)) is None                  # < 12 variaciones
    per = [f"{2000 + k // 4}Q{k % 4 + 1}" for k in range(40)]
    noise = np.random.default_rng(1).normal(0, 0.002, 40)              # sintético, solo prueba
    x = np.exp(np.cumsum([0.01 + (0.05 if k % 4 == 0 else -0.0167) for k in range(40)] + noise))
    t = seasonal_test(per, x)
    assert t["r2"] > 0.95 and t["p"] < 1e-6                                 # estacionalidad pura


def test_seasonality_long_series_criterion():
    """D-35: el PIB nominal trimestral del INE (1990–2024, sin desestacionalizar) tiene R² 0,17
    pero p ≈ 1e-5 con 139 variaciones: avisa por el criterio de series largas."""
    from pathlib import Path
    from engine.countries.mapping import build_csv
    from engine.countries.tabular import read_table
    from engine.countries.validate import is_seasonal, seasonal_test
    from engine.potential.data import parse_csv
    f = Path(__file__).resolve().parent / "fixtures" / "fuentes" / "ine_bol_pib_gasto_corrientes.xlsx"
    text, _ = build_csv(read_table(f.read_bytes(), f.name), [{"index": 6, "target": "Y"}])
    ds = parse_csv(text)
    t = seasonal_test(ds.periods, ds.columns["Y"])
    assert t["n"] == 139 and 0.10 < t["r2"] < 0.25 and t["p"] < 0.001 and is_seasonal(t)
    assert not is_seasonal({"r2": 0.17, "p": 1e-5, "n": 33})                # serie corta: no
    assert not is_seasonal({"r2": 0.12, "p": 0.30, "n": 33})                # Bolivia ajustada
