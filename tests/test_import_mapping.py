"""Periodos, correspondencia de columnas y CSV del importador (D-35, etapa 16.2)."""
import datetime as dt
import json
import math
from pathlib import Path

import pytest

from engine.countries.mapping import MappingError, build_csv, propose, table_context
from engine.countries.periods import PeriodError, interpret, parse_label
from engine.countries.tabular import read_table
from engine.countries.validate import validate_package
from engine.potential.data import parse_csv

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "fuentes"
INE_GAS = FIX / "ine_bol_pib_gasto_corrientes.xlsx"
INE_ACT = FIX / "ine_bol_pib_actividad_corrientes.xlsx"


# --------------------------------------------------------------------------- etiquetas

@pytest.mark.parametrize("label, kind, year, sub, mark", [
    (1990, "year", 1990, None, ""), ("2019(p)", "year", 2019, None, "(p)"),
    ("2019 (p)", "year", 2019, None, "(p)"), ("2019p", "year", 2019, None, "p"),
    ("2020*", "year", 2020, None, "*"),
    (" I   Trimestre", "quarter", None, 1, ""), ("IV Trim.", "quarter", None, 4, ""),
    ("T3", "quarter", None, 3, ""), ("2do trimestre", "quarter", None, 2, ""),
    ("2024Q1", "quarter", 2024, 1, ""), ("2024-Q2", "quarter", 2024, 2, ""),
    ("2024 T3", "quarter", 2024, 3, ""), ("T4 2024", "quarter", 2024, 4, ""),
    ("1T2024", "quarter", 2024, 1, ""), ("I Trim. 2024", "quarter", 2024, 1, ""),
    ("III Trimestre 2024", "quarter", 2024, 3, ""), ("Trim. IV 2024", "quarter", 2024, 4, ""),
    ("Primer trimestre de 2024", "quarter", 2024, 1, ""), ("2024 IV", "quarter", 2024, 4, ""),
    ("2024 IV (p)", "quarter", 2024, 4, "(p)"),
    ("2024-01", "month", 2024, 1, ""), ("2024/11", "month", 2024, 11, ""),
    ("2024M01", "month", 2024, 1, ""), ("2024m7", "month", 2024, 7, ""),
    ("01/2024", "month", 2024, 1, ""), ("ene-24", "month", 2024, 1, ""),
    ("Ene. 2024", "month", 2024, 1, ""), ("enero 2024", "month", 2024, 1, ""),
    ("Enero de 2024", "month", 2024, 1, ""), ("2024 diciembre", "month", 2024, 12, ""),
    ("Set-23", "month", 2023, 9, ""), ("Septiembre 2023", "month", 2023, 9, ""),
    ("Aug-99", "month", 1999, 8, ""), ("Febrero", "month", None, 2, ""),
    ("2026-06-30", "date", 2026, 6, ""), (dt.datetime(2026, 7, 31), "date", 2026, 7, ""),
    ("PIB", "none", None, None, ""), (1990.5, "none", None, None, ""),
])
def test_parse_label(label, kind, year, sub, mark):
    p = parse_label(label)
    assert (p.kind, p.year, p.sub, p.mark) == (kind, year, sub, mark)


def test_interpret_nested_ine():
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    r = interpret(t.labels)
    assert r.frequency == "trimestral" and r.nested and not r.descending
    kept = [p for p in r.periods if p]
    assert kept[0] == "1990Q1" and kept[-1] == "2024Q4" and len(kept) == 140
    assert len(r.dropped) == 35 and r.dropped[0] == "1990" and "2019(p)" in r.dropped
    assert r.marks["2024Q4"] == "(p)" and "1995Q1" not in r.marks


def test_interpret_variants():
    assert interpret(["2020", "2021", "2022"]).frequency == "anual"
    r = interpret(["2024-03", "2024-02", "2024-01"])
    assert r.frequency == "mensual" and r.descending
    r = interpret(["2024", "Enero", "Febrero", "2025", "Enero"])
    assert r.periods == [None, "2024-01", "2024-02", None, "2025-01"]
    r = interpret(["2026-06-29", "2026-06-30", "2026-07-01"])
    assert r.daily and r.periods == ["2026-06", "2026-06", "2026-07"]


@pytest.mark.parametrize("labels, msg", [
    (["2024Q1", "2024-02"], "mezcla"),
    (["I Trimestre", "II Trimestre"], "sin año"),
    (["2024Q1", "2024Q1"], "repetidos"),
    (["2024Q2", "2024Q1", "2024Q3"], "orden"),
    (["2024", "PIB total"], "no se reconocen"),
])
def test_interpret_errors(labels, msg):
    with pytest.raises(PeriodError, match=msg):
        interpret(labels)


# --------------------------------------------------------------------------- propuesta

def test_context_and_proposal_ine_current_prices():
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    ctx = table_context(t)
    assert ctx["nominal"] and not ctx["real"] and ctx["magnitude"] == "miles"
    cols = {c["name"]: c for c in propose(t)["columns"]}
    assert cols["PIB A PRECIOS DE MERCADO"]["target"] == "Y"
    assert cols["GASTO DE CONSUMO FINAL DE LOS HOGARES E IPSFL"]["target"] == "C"
    assert cols["GASTO DE CONSUMO FINAL DE LA ADMINISTRACIÓN PÚBLICA"]["target"] == "G"
    assert cols["FORMACIÓN BRUTA DE CAPITAL FIJO"]["target"] == "I"
    assert cols["EXPORTACIONES DE BIENES Y SERVICIOS"]["target"] == "X"
    assert cols["Menos: IMPORTACIONES DE BIENES Y SERVICIOS"]["target"] == "IM"
    assert cols["VARIACIÓN DE EXISTENCIAS"]["target"] is None
    y = cols["PIB A PRECIOS DE MERCADO"]
    assert y["confidence"] == "baja" and "precios corrientes" in y["warnings"][0]


def test_proposal_activity_table_ignores_supply_side_items():
    t = read_table(INE_ACT.read_bytes(), INE_ACT.name)
    cols = {c["name"]: c for c in propose(t)["columns"]}
    assert cols["PIB A PRECIOS DE MERCADO"]["target"] == "Y"
    assert cols["PIB A PRECIOS BÁSICOS"]["target"] is None
    assert cols["DERECHOS DE IMPORTACIÓN, IVA, IT Y OTROS IMPUESTOS INDIRECTOS"]["target"] is None
    assert sum(c["target"] is not None for c in cols.values()) == 1


def test_proposal_growth_table_rejects_levels():
    """Cuadro de «variación acumulada» (como el 02.01.02 del INE): no sirve para niveles."""
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    t.title = ["BOLIVIA: VARIACIÓN ACUMULADA DEL PRODUCTO INTERNO BRUTO A PRECIOS CONSTANTES",
               "(En porcentaje)"]
    r = propose(t)
    assert r["context"]["growth"] and r["context"]["cumulative"]
    assert all(c["target"] is None for c in r["columns"])
    assert "variaciones" in r["columns"][-1]["warnings"][0]


def _table(text, name="t.csv"):
    return read_table(text.encode("utf-8"), name)


def test_proposal_rates_index_and_units():
    t = _table("Tasas de interés y precios\nMes;Tasa activa (%);Tasa pasiva;IPC (base 2016=100);"
               "Tipo de cambio oficial;Desempleo\n"
               "ene-24;8,5;2,1;110,2;6,96;4,1\nfeb-24;8,6;2,2;110,5;6,96;4,0\n")
    cols = {c["target"]: c for c in propose(t)["columns"]}
    assert cols["i"]["scale"] == 0.01 and cols["i"]["unit"] == "porcentaje"
    assert cols["i_pasiva"]["scale"] == 0.01
    assert cols["pi"]["transform"] == "yoy" and cols["pi"]["scale"] == 1.0
    assert cols["S"]["scale"] == 1.0 and cols["u"]["scale"] == 0.01



def test_proposal_rate_column_under_index_title():
    """Error 64: «Inflación interanual (%)» bajo el título «Índice de precios…» es una tasa."""
    t = _table("Índice de precios al consumidor\nMes;Inflación interanual (%)\n"
               "ene-24;2,0\nfeb-24;2,1\n")
    (c,) = propose(t)["columns"]
    assert c["target"] == "pi" and c["transform"] is None and c["scale"] == 0.01
    t = _table("Índice de precios al consumidor\nMes;IPC general\nene-24;110,2\nfeb-24;110,5\n")
    (c,) = propose(t)["columns"]
    assert c["target"] == "pi" and c["transform"] == "yoy"

def test_proposal_duplicate_targets_and_unknown():
    t = _table("periodo,PIB real,PIB nominal,Otra cosa\n2020,1,2,3\n2021,1,2,3\n")
    cols = propose(t)["columns"]
    assert cols[0]["target"] == "Y" and cols[1]["target"] is None
    assert any("ya corresponde" in w for w in cols[1]["warnings"])
    assert cols[2]["target"] is None and cols[2]["reason"].startswith("Sin correspondencia")


# --------------------------------------------------------------------------- CSV de la aplicación

def test_build_from_ine_quarterly():
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    text, rep = build_csv(t, [{"index": 6, "target": "Y", "scale": 0.001},
                              {"index": 1, "target": "C", "scale": 0.001}],
                          source_label="020201.xlsx, hoja 02.02.01",
                          header={"fuente": "INE, cuadro 02.02.01", "unidades": "millones de Bs"})
    ds = parse_csv(text)
    assert ds.frequency == "trimestral" and ds.periods[0] == "1990Q1" and ds.periods[-1] == "2024Q4"
    assert len(ds.periods) == 140 and rep["n_dropped"] == 35 and rep["nested"]
    assert ds.columns["Y"][0] == pytest.approx(3557.912390303313)    # 1990T1, en millones
    assert ds.meta["fuente"] == "INE, cuadro 02.02.01"
    assert "Y ← «PIB A PRECIOS DE MERCADO» × 0.001" in ds.meta["columnas_importadas"]
    assert ds.meta["importado_de"] == "020201.xlsx, hoja 02.02.01"
    assert "(p)" in ds.meta["marcas_de_origen"]


def test_build_monthly_index_and_rates_to_quarterly():
    rows = ["Mes;Tasa activa;IPC"]
    for k in range(36):                                   # 2022-01 … 2024-12
        y, m = 2022 + k // 12, k % 12 + 1
        rows.append(f"{m:02d}/{y};{8 + 0.1 * (k % 3):.1f};{100 * 1.004 ** k:.4f}".replace(".", ","))
    t = _table("\n".join(rows) + "\n", "bcb.csv")
    prop = {c["target"]: c for c in propose(t)["columns"]}
    text, rep = build_csv(t, list(prop.values()))
    ds = parse_csv(text)
    assert rep["aggregation"] and rep["frequency"] == "trimestral"
    assert ds.periods[0] == "2022Q1" and ds.periods[-1] == "2024Q4"
    assert all(math.isnan(v) for v in ds.columns["pi"][:4])             # 2022: sin interanual
    assert ds.columns["pi"][4] == pytest.approx(1.004 ** 12 - 1, rel=1e-3)
    assert ds.columns["i"][0] == pytest.approx(0.081)                     # media, en fracción
    assert ds.meta["agregado_de"] == "mensual"


def test_build_daily_exchange_rate_and_descending():
    rows = ["Fecha,Tipo de cambio"]
    d = dt.date(2026, 9, 30)
    while d >= dt.date(2026, 7, 1):                       # de más reciente a más antiguo
        rows.append(f"{d.isoformat()},{12 + (d.month - 7) * 0.5}")
        d -= dt.timedelta(days=1)
    t = _table("\n".join(rows) + "\n", "tc.csv")
    text, rep = build_csv(t, [{"index": 0, "target": "S"}])
    ds = parse_csv(text)
    assert rep["daily"] and ds.periods == ["2026Q3"]
    assert ds.columns["S"][0] == pytest.approx(12.5)


@pytest.mark.parametrize("mapping, msg", [
    ([], "ninguna columna"),
    ([{"index": 0, "target": None}], "ninguna columna"),
    ([{"index": 9, "target": "Y"}], "origen no válida"),
    ([{"index": 0, "target": "Zeta"}], "destino desconocida"),
    ([{"index": 0, "target": "Y"}, {"index": 1, "target": "Y"}], "Dos columnas"),
    ([{"index": 0, "target": "Y", "scale": 0}], "Escala"),
    ([{"index": 0, "target": "Y", "scale": "x"}], "Escala"),
    ([{"index": 0, "target": "Y", "transform": "log"}], "Transformación"),
    ("nada", "no es válida"),
])
def test_build_errors(mapping, msg):
    t = _table("periodo,A,B\n2020,1,2\n2021,1,2\n")
    with pytest.raises(MappingError, match=msg):
        build_csv(t, mapping)


def test_built_csv_validates():
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    text, _ = build_csv(t, [{"index": 6, "target": "Y", "scale": 0.001}],
                        header={"fuente": "INE", "unidades": "millones de Bs corrientes"})
    meta = json.loads((ROOT / "tests/fixtures/countries/BOL/country.json").read_text("utf-8"))
    meta.update(iso3="ZZI", name="Prueba", breaks={"trimestral": []}, default_dataset="trimestral")
    rep = validate_package(meta, {"trimestral.csv": text}, run_model=False)
    assert rep["ok"], [i for i in rep["items"] if i["level"] == "error"]
    # el PIB sin desestacionalizar del INE avisa (D-33)
    assert any(i["code"] == "seasonal" for i in rep["items"])
