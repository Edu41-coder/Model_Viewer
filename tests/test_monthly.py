"""Series mensuales → trimestrales al importar (D-33, etapa 15.3)."""
import json
import math
from pathlib import Path

import pytest

from engine.countries import monthly
from engine.countries.monthly import MonthlyError, aggregate, is_monthly, map_break, parse_month
from engine.countries.validate import validate_package
from engine.potential.data import parse_csv

ROOT = Path(__file__).resolve().parents[1]


def _csv(rows, cols=("Y", "pi", "K"), head=("# fuente: prueba", "# unidades: millones")):
    out = list(head) + ["periodo," + ",".join(cols)]
    out += [",".join([p] + [("" if v is None else str(v)) for v in vals]) for p, *vals in rows]
    return "\n".join(out) + "\n"


def _months(y0, m0, n):
    y, m = y0, m0
    for _ in range(n):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def test_parse_month_formats():
    assert parse_month("2015-01") == (2015, 1)
    assert parse_month("2015M01") == (2015, 1)
    assert parse_month("2015m1") == (2015, 1)
    assert parse_month(" 2015/12 ") == (2015, 12)
    assert parse_month("2015-13") is None
    assert parse_month("2015Q1") is None
    assert parse_month("2015") is None


def test_is_monthly():
    assert is_monthly(_csv([("2015-01", 1, 0.1, 5)]))
    assert not is_monthly(_csv([("2015Q1", 1, 0.1, 5)]))
    assert not is_monthly(_csv([("2015", 1, 0.1, 5)]))


def test_rules_sum_mean_last():
    rows = [(f"{y}M{m}", 10 * m, 0.01 * m, 100 + m) for y, m in _months(2015, 1, 6)]
    q, s = aggregate(_csv(rows))
    ds = parse_csv(q)
    assert ds.frequency == "trimestral" and ds.periods == ["2015Q1", "2015Q2"]
    assert list(ds.columns["Y"]) == [60, 150]                       # suma
    assert ds.columns["pi"][0] == pytest.approx(0.02)               # media
    assert list(ds.columns["K"]) == [103, 106]                      # último mes
    assert s["rules"] == {"Y": "sum", "pi": "mean", "K": "last"}
    assert ds.meta["agregado_de"] == "mensual"
    assert "suma: Y" in ds.meta["agregacion"] and "último mes: K" in ds.meta["agregacion"]
    assert ds.meta["fuente"] == "prueba"


def test_flows_mean_for_indices():
    rows = [(f"2015-{m:02d}", 100 + m, 0.0, 1) for _, m in _months(2015, 1, 3)]
    q, s = aggregate(_csv(rows), flows="mean")
    assert parse_csv(q).columns["Y"][0] == pytest.approx(102)
    assert s["flows_label"] == "media"
    with pytest.raises(MonthlyError):
        aggregate(_csv(rows), flows="median")


def test_incomplete_quarters_edges_and_inner():
    # 2015-02 … 2016-01, sin 2015-08: 2015Q1 y 2016Q1 incompletos (extremos), 2015Q3 interior
    rows = [(f"{y}-{m:02d}", 1, 0.0, 1) for y, m in _months(2015, 2, 12) if (y, m) != (2015, 8)]
    q, s = aggregate(_csv(rows))
    ds = parse_csv(q)
    assert ds.periods == ["2015Q2", "2015Q3", "2015Q4"]
    assert math.isnan(ds.columns["Y"][1])
    assert s["dropped_edges"] == ["2015Q1", "2016Q1"] and s["dropped_inner"] == ["2015Q3"]
    assert any("fila vacía" in t for t in monthly.summary_text(s))


def test_missing_value_leaves_quarter_value_empty():
    rows = [("2015-01", 1, 0.1, 1), ("2015-02", 1, None, 1), ("2015-03", 1, 0.1, 1)]
    q, s = aggregate(_csv(rows))
    ds = parse_csv(q)
    assert ds.columns["Y"][0] == 3 and math.isnan(ds.columns["pi"][0])
    assert s["partial_nan"] == 1


def test_breaks_and_unknown_columns():
    rows = [(f"{y}-{m:02d}", 1, 2) for y, m in _months(2011, 1, 24)]
    text = _csv(rows, cols=("Y", "otra"), head=("# rupturas: 2011-11, 2012Q2, 2011M12",))
    q, s = aggregate(text)
    ds = parse_csv(q)
    assert ds.meta["rupturas"] == "2011Q4, 2012Q2"
    assert s["breaks"] == {"2011-11": "2011Q4", "2011M12": "2011Q4"}
    assert s["unknown"] == ["otra"] and s["rules"]["otra"] == "mean"
    assert ds.breaks() == [2011.75, 2012.25]


def test_projection_flag_max():
    rows = [("2026-01", 1, 0), ("2026-02", 1, 0), ("2026-03", 1, 1)]
    q, _ = aggregate(_csv(rows, cols=("Y", "Y_proyeccion")))
    assert parse_csv(q).columns["Y_proyeccion"][0] == 1


@pytest.mark.parametrize("rows, msg", [
    ([("2015-01", 1), ("2015Q2", 1)], "no son meses"),
    ([("2015-01", 1), ("2015-01", 2)], "repetidos"),
    ([("2015-01", 1), ("2015-02", 1)], "ningún trimestre completo"),
    ([("2015-01", "abc"), ("2015-02", 1)], "no numérico"),
])
def test_errors(rows, msg):
    with pytest.raises(MonthlyError, match=msg):
        aggregate(_csv(rows, cols=("Y",)))


def test_rerun_replaces_aggregation_header():
    rows = [(f"2015-{m:02d}", 1) for m in (1, 2, 3)]
    q, _ = aggregate(_csv(rows, cols=("Y",), head=("# agregacion: vieja", "# agregado_de: x")))
    assert q.count("# agregacion:") == 1 and "vieja" not in q


def test_aggregated_csv_passes_structure_validation():
    rows = [(f"{y}-{m:02d}", 100 * (1.002 ** i), 0.03, 0.05)
            for i, (y, m) in enumerate(_months(2010, 1, 15 * 12))]
    q, s = aggregate(_csv(rows, cols=("Y", "pi", "i")))
    assert s["quarters"] == 60
    meta = json.loads((ROOT / "tests/fixtures/countries/BOL/country.json").read_text("utf-8"))
    meta.update(iso3="ZZM", name="Prueba mensual", breaks={"anual": [], "trimestral": []},
                default_dataset="trimestral")
    rep = validate_package(meta, {"trimestral.csv": q})
    errors = [i for i in rep["items"] if i["level"] == "error"]
    assert not errors, errors
