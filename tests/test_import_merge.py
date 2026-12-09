"""Fusión por periodo de datos importados (D-35, etapa 16.3)."""
import shutil
from pathlib import Path

import pytest

from engine.countries import merge as mg
from engine.countries.mapping import build_csv
from engine.countries.merge import (MergeError, import_entries, merge, preview, reapply_imports,
                                    strip_imports)
from engine.countries.tabular import read_table
from engine.potential.data import parse_csv
from engine.tools import fetch_bolivia as fb

ROOT = Path(__file__).resolve().parents[1]
BOL = ROOT / "tests" / "fixtures" / "countries" / "BOL"
INE_GAS = ROOT / "tests" / "fixtures" / "fuentes" / "ine_bol_pib_gasto_corrientes.xlsx"
# serie trimestral de Bolivia anterior a D-36 (2017Q1–2025Q2): las pruebas de fusión cuentan con
# que lo importado de 1990–2016 son periodos nuevos
TRIM = (ROOT / "tests" / "fixtures" / "fuentes" / "bol_trimestral_2017_2025.csv").read_text(
    encoding="utf-8")


def ine_quarterly(cols=((6, "Y"), (1, "C"))):
    t = read_table(INE_GAS.read_bytes(), INE_GAS.name)
    text, _ = build_csv(t, [{"index": i, "target": c, "scale": 0.001} for i, c in cols],
                        source_label="020201.xlsx, hoja 02.02.01")
    return text


def pi_quarterly():
    rows = ["periodo,pi"] + [f"{y}Q{q},{0.02 + 0.001 * q}" for y in range(2016, 2027)
                             for q in range(1, 5)]
    return "# columnas_importadas: pi ← «IPC» (variación interanual del índice)\n" + "\n".join(rows) + "\n"


@pytest.mark.parametrize("name", ["anual.csv", "anual_con_proyecciones.csv", "trimestral.csv"])
def test_render_is_byte_identical(name):
    text = (BOL / name).read_text(encoding="utf-8")
    assert mg._Csv(text).render() == text


def test_preview_new_column_and_level_mismatch():
    p = preview(TRIM, ine_quarterly())
    cols = {c["column"]: c for c in p["columns"]}
    y, c = cols["Y"], cols["C"]
    assert y["exists"] and y["n_overlap"] == 32 and y["n_new_cells"] == 108     # 2017–2024 comunes
    assert y["ratio"] > 1.02 and "otra base" in y["warnings"][0] and y["can_splice"]
    assert y["default_mode"] == "skip"   # D-35: niveles distintos → no importar por defecto
    assert not c["exists"] and c["n_new_cells"] == 140 and c["default_mode"] == "fill"
    assert y["new_periods"] == "1990Q1..2016Q4"
    assert p["existing"]["first"] == "2017Q1" and not p["warnings"]


def test_fill_keeps_existing_values_and_strip_restores_bytes():
    text, rep = merge(TRIM, pi_quarterly(), date="2026-12-08")
    assert rep["columns"]["pi"] == {"mode": "fill", "cells": 44} and rep["n_cells"] == 44
    ds = parse_csv(text)
    assert ds.periods[0] == "2016Q1" and ds.periods[-1] == "2026Q4"
    k = ds.periods.index("2017Q1")
    assert ds.columns["Y"][k] == parse_csv(TRIM).columns["Y"][0]             # Y intacta
    e = import_entries(text)
    assert len(e) == 1 and e[0]["col"] == "pi" and e[0]["periodos"] == "2016Q1..2026Q4"
    assert e[0]["modo"] == "fill" and e[0]["fecha"] == "2026-12-08" and "IPC" in e[0]["origen"]
    auto, entries = strip_imports(text)
    assert auto == TRIM and len(entries) == 1                                 # byte a byte
    assert reapply_imports(TRIM, text) == text


def test_fill_y_backwards_and_modes():
    imp = ine_quarterly()
    text, rep = merge(TRIM, imp, {"C": "skip"})
    assert rep["columns"]["Y"]["cells"] == 108 and rep["columns"]["C"]["mode"] == "skip"
    ds = parse_csv(text)
    assert ds.periods[0] == "1990Q1" and "C" not in ds.columns
    assert ds.columns["Y"][ds.periods.index("2017Q1")] == parse_csv(TRIM).columns["Y"][0]
    assert strip_imports(text)[0] == TRIM
    # empalmar (error 65): el tramo 1990–2016 se reescala con el cociente del primer año común
    # (2017), no con la mediana de 2017–2024: no hay salto de nivel en la unión
    text, rep = merge(TRIM, imp, {"Y": "splice", "C": "skip"})
    f = rep["columns"]["Y"]["factor"]
    ds = parse_csv(text)
    raw = parse_csv(imp)
    tr = parse_csv(TRIM)
    q17 = [f"2017Q{i}" for i in range(1, 5)]
    f17 = (sum(tr.columns["Y"][tr.periods.index(p)] for p in q17)
           / sum(raw.columns["Y"][raw.periods.index(p)] for p in q17))
    assert f == pytest.approx(f17, rel=1e-12) and rep["columns"]["Y"]["factors"] == {"before": f}
    assert ds.columns["Y"][0] == pytest.approx(raw.columns["Y"][0] * f)
    y = ds.columns["Y"]
    a16 = sum(y[ds.periods.index(f"2016Q{i}")] for i in range(1, 5))
    a17 = sum(y[ds.periods.index(p)] for p in q17)
    r16 = sum(raw.columns["Y"][raw.periods.index(f"2016Q{i}")] for i in range(1, 5))
    r17 = sum(raw.columns["Y"][raw.periods.index(p)] for p in q17)
    assert a17 / a16 == pytest.approx(r17 / r16, rel=1e-9)   # el crecimiento de 2017 se conserva
    assert "modo=splice × " in text and strip_imports(text)[0] == TRIM
    # reemplazar: lo importado gana; la comprobación ya no puede restaurar el original
    text, rep = merge(TRIM, imp, {"Y": "replace", "C": "skip"})
    assert rep["columns"]["Y"]["cells"] == 140
    assert strip_imports(text)[0] != TRIM


def test_new_series_and_errors():
    text, rep = merge(None, ine_quarterly(), {"C": "skip"})
    assert rep["new_series"] and list(parse_csv(text).columns) == ["Y"]
    assert "importado_de" in text and "# importado_1: col=Y" in text
    with pytest.raises(MergeError, match="anual"):
        merge((BOL / "anual.csv").read_text(encoding="utf-8"), pi_quarterly())
    with pytest.raises(MergeError, match="Modo no válido"):
        merge(TRIM, pi_quarterly(), {"pi": "borrar"})
    with pytest.raises(MergeError, match="no añade ningún dato"):
        merge(TRIM, pi_quarterly(), {"pi": "skip"})
    text, _ = merge(TRIM, pi_quarterly())
    with pytest.raises(MergeError, match="no añade ningún dato"):
        merge(text, pi_quarterly())                                          # ya estaba todo
    with pytest.raises(MergeError, match="empalmar"):
        merge(TRIM, pi_quarterly(), {"pi": "splice"})


def test_gap_warning():
    rows = "periodo,pi\n2000Q1,0.01\n2000Q2,0.02\n"
    p = preview(TRIM, rows)
    assert "hueco" in p["warnings"][0]


def test_second_import_numbering():
    text, _ = merge(TRIM, pi_quarterly())
    imp2 = "periodo,i\n2020Q1,0.08\n2020Q2,0.081\n"
    text, _ = merge(text, imp2)
    ns = [e["n"] for e in import_entries(text)]
    assert ns == [1, 2]
    assert strip_imports(text)[0] == TRIM


def test_fetch_bolivia_check_and_build_keep_imports(tmp_path, monkeypatch, capsys):
    """La comprobación ignora lo importado y la reconstrucción lo conserva (D-35)."""
    root = tmp_path / "countries"
    shutil.copytree(ROOT / "tests" / "fixtures" / "countries", root)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(root))
    raw = next((ROOT / "tests" / "fixtures" / "bolivia_raw").iterdir())
    assert fb.build(check=True, raw=raw) == 0
    trim = (root / "BOL" / "trimestral.csv").read_text(encoding="utf-8")   # la del paquete
    merged, _ = merge(trim, pi_quarterly(), date="2026-12-08")
    (root / "BOL" / "trimestral.csv").write_text(merged, encoding="utf-8")
    capsys.readouterr()
    assert fb.build(check=True, raw=raw) == 0
    out = capsys.readouterr().out
    assert "trimestral.csv: al día (con datos importados: pi 2016Q1..2026Q4 [fill])" in out
    assert fb.build(raw=raw) == 0                                             # regenera
    assert (root / "BOL" / "trimestral.csv").read_text(encoding="utf-8") == merged
    replaced, _ = merge(trim, ine_quarterly(), {"Y": "replace", "C": "skip"})
    (root / "BOL" / "trimestral.csv").write_text(replaced, encoding="utf-8")
    assert fb.build(check=True, raw=raw) == 1                                 # Y reemplazada
