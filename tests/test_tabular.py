"""Lector general de tablas del importador (D-35, etapa 16.1)."""
import datetime as dt
import io
from pathlib import Path

import openpyxl
import pytest

from engine.countries import tabular
from engine.countries.tabular import (TableError, looks_like_period, parse_number, read_grid,
                                      read_table)

FIX = Path(__file__).resolve().parent / "fixtures" / "fuentes"
INE_ACT = FIX / "ine_bol_pib_actividad_corrientes.xlsx"     # INE, cuadro 01.02.01 (real)
INE_GAS = FIX / "ine_bol_pib_gasto_corrientes.xlsx"         # INE, cuadro 02.02.01 (real)
INE_GAS_XLS = FIX / "ine_bol_pib_gasto_corrientes.xls"      # el mismo, guardado como .xls


def xlsx_bytes(rows, sheets=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Datos"
    for r in rows:
        ws.append(list(r))
    for name, rr in (sheets or {}).items():
        s = wb.create_sheet(name)
        for r in rr:
            s.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# --------------------------------------------------------------------------- números y periodos

@pytest.mark.parametrize("text, dec, value", [
    ("1.234,5", ",", 1234.5), ("1,234.5", ".", 1234.5), ("3,5", ",", 3.5), ("3.5", ".", 3.5),
    ("12 345,6", ",", 12345.6), ("−2,5", ",", -2.5), ("(4,0)", ",", -4.0), ("5,25%", ",", 5.25),
    ("1'234.5", ".", 1234.5), (7, ".", 7.0), (2.5, ",", 2.5),
    ("n.d.", ",", None), ("...", ".", None), ("-", ".", None), ("abc", ".", None),
    ("2019(p)", ".", None), ("", ".", None), (None, ".", None), (float("nan"), ".", None),
])
def test_parse_number(text, dec, value):
    assert parse_number(text, dec) == (pytest.approx(value) if value is not None else None)


@pytest.mark.parametrize("v, ok", [
    (1990, True), (1990.0, True), ("2019(p)", True), (" I   Trimestre", True), ("IV Trim.", True),
    ("2024Q1", True), ("T1 2024", True), ("ene-24", True), ("Enero 2024", True),
    ("2024-01", True), ("01/2024", True), (dt.datetime(2024, 1, 31), True),
    (1990.5, False), (123456, False), ("PIB A PRECIOS DE MERCADO", False),
    ("(En miles de bolivianos)", False), (None, False), ("Fuente: INE", False),
])
def test_looks_like_period(v, ok):
    assert looks_like_period(v) is ok


# --------------------------------------------------------------------------- ficheros reales del INE

@pytest.mark.parametrize("path", [INE_GAS, INE_GAS_XLS])
def test_ine_expenditure_table(path):
    t = read_table(path.read_bytes(), path.name)
    assert t.format == path.suffix[1:] and t.orientation == "rows"
    assert len(t.labels) == 35 * 5                            # año (total) + 4 trimestres, 1990–2024
    assert t.labels[:3] == ["1990", "I Trimestre", "II Trimestre"]
    assert "2019(p)" in t.labels and t.labels[-1] == "IV Trimestre"
    assert t.columns[-1] == "PIB A PRECIOS DE MERCADO" and len(t.columns) == 7
    assert t.columns[5] == "Menos: IMPORTACIONES DE BIENES Y SERVICIOS"
    assert "A PRECIOS CORRIENTES" in t.title[0] and t.title[1] == "(En miles de bolivianos)"
    assert t.notes == ["Fuente: Instituto Nacional de Estadística", "(p): Preliminar"]
    pib = t.values[-1]
    assert pib[0] == pytest.approx(15443136.460908767)       # 1990 (total anual)
    assert pib[1] + pib[2] + pib[3] + pib[4] == pytest.approx(pib[0], rel=1e-9)
    assert not t.text_cells and not t.skipped_rows


def test_ine_activity_table_and_sheets():
    t = read_table(INE_ACT.read_bytes(), INE_ACT.name)
    assert len(t.columns) == 15 and t.columns[0] == "AGRICULTURA, SILVICULTURA, CAZA Y PESCA"
    assert t.columns[1] == "PETRÓLEO CRUDO Y GAS NATURAL"         # espacios dobles normalizados
    assert t.sheets == ["01.02.01"] and t.sheet == "01.02.01"
    s = t.summary()
    assert s["columns"][-1]["first"] == "1990" and s["columns"][-1]["last"] == "IV Trimestre"


def test_xls_sheet_choice():
    data = INE_GAS_XLS.read_bytes()
    assert read_grid(data, "x.xls").sheets == ["02.02.01", "Notas"]
    with pytest.raises(TableError, match="periodos"):
        read_table(data, "x.xls", sheet="Notas")
    with pytest.raises(TableError, match="No existe la hoja"):
        read_table(data, "x.xls", sheet="Otra")


# --------------------------------------------------------------------------- CSV variados

def test_csv_semicolon_decimal_comma_latin1():
    text = ("Banco Central: tasas de interés efectivas (en %)\n"
            ";;\n"
            "Mes;Tasa activa;Tasa pasiva\n"
            "ene-24;8,52;2,10\n"
            "feb-24;8,61;n.d.\n"
            "mar-24;1.008,70;2,30\n"
            "\n"
            "Fuente: BCB; elaboración propia\n")
    t = read_table(text.encode("cp1252"), "tasas.csv")
    assert (t.encoding, t.separator, t.decimal) == ("cp1252", ";", ",")
    assert t.labels == ["ene-24", "feb-24", "mar-24"]
    assert t.columns == ["Tasa activa", "Tasa pasiva"]
    assert t.values[0] == [8.52, 8.61, 1008.7] and t.values[1] == [2.1, None, 2.3]
    assert t.text_cells == {"Tasa pasiva": 1}
    assert t.title == ["Banco Central: tasas de interés efectivas (en %)"]
    assert t.notes == ["Fuente: BCB elaboración propia"]


def test_csv_comma_utf8_and_tab():
    t = read_table("periodo,Y,pi\n2020,100.5,0.03\n2021,103,0.04\n".encode("utf-8-sig"), "a.csv")
    assert (t.separator, t.decimal, t.encoding) == (",", ".", "utf-8")
    assert t.labels == ["2020", "2021"] and t.values[0] == [100.5, 103.0]
    t = read_table(b"Fecha\tIPC\n2024-01\t101,2\n2024-02\t101,9\n", "ipc.txt")
    assert (t.separator, t.decimal) == ("\t", ",") and t.values[0] == [101.2, 101.9]


def test_two_row_header_and_duplicate_names():
    rows = [("Cuadro 5",), (None, "Tasa", "Tasa", "Tipo"), ("Periodo", "activa", "pasiva", "de cambio"),
            (2020, 8.1, 2.0, 6.96), (2021, 8.0, 2.1, 6.96)]
    t = read_table(xlsx_bytes(rows), "t.xlsx")
    assert t.columns == ["Tasa activa", "Tasa pasiva", "Tipo de cambio"]
    t = read_table(xlsx_bytes([("Año", "X", "X"), (2020, 1, 2), (2021, 3, 4)]), "d.xlsx")
    assert t.columns == ["X", "X (2)"]


# --------------------------------------------------------------------------- periodos en columnas

def test_periods_in_columns_are_transposed():
    rows = [("Índice de precios al consumidor (base 2016 = 100)",), (),
            ("Serie", "Ene. 2024", "Feb. 2024", "Mar. 2024", "Abr. 2024"),
            ("IPC general", 110.2, 110.5, 111.0, 111.3),
            ("IPC alimentos", 115.0, 115.9, 116.4, 117.0),
            (), ("Fuente: INE",)]
    t = read_table(xlsx_bytes(rows), "ipc.xlsx")
    assert t.orientation == "columns"
    assert t.labels == ["Ene. 2024", "Feb. 2024", "Mar. 2024", "Abr. 2024"]
    assert t.columns == ["IPC general", "IPC alimentos"]
    assert t.values[1] == [115.0, 115.9, 116.4, 117.0]
    assert t.title == ["Índice de precios al consumidor (base 2016 = 100)"]


def test_excel_dates_as_periods():
    rows = [("Fecha", "S"), (dt.datetime(2026, 6, 30), 9.73), (dt.datetime(2026, 7, 31), 12.4)]
    t = read_table(xlsx_bytes(rows), "tc.xlsx")
    assert t.labels == ["2026-06-30", "2026-07-31"] and t.values[0] == [9.73, 12.4]


# --------------------------------------------------------------------------- errores y límites

def test_errors_and_limits(monkeypatch):
    with pytest.raises(TableError, match="vacío"):
        read_grid(b"", "a.csv")
    with pytest.raises(TableError, match="no es texto ni Excel"):
        read_grid(b"\x00\x01\x02binario", "a.bin")
    with pytest.raises(TableError, match="no parece un Excel"):
        read_grid(b"esto no es un excel", "a.xlsx")
    with pytest.raises(TableError, match=".ods"):
        read_grid(b"texto", "a.ods")
    with pytest.raises(TableError, match="xlsx"):
        read_grid(b"PK\x03\x04roto", "a.xlsx")
    with pytest.raises(TableError, match="xls"):
        read_grid(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1roto", "a.xls")
    with pytest.raises(TableError, match="ninguna columna con periodos"):
        read_table(b"a;b\nx;1\ny;2\n", "a.csv")
    with pytest.raises(TableError, match="periodos"):            # un solo periodo
        read_table(b"periodo;Y\n2020;1\n", "a.csv")
    with pytest.raises(TableError, match="dos periodos con datos"):
        read_table(b"periodo;Y\n2020;1\n2021;n.d.\n", "a.csv")
    monkeypatch.setattr(tabular, "MAX_BYTES", 10)
    with pytest.raises(TableError, match="MiB"):
        read_grid(b"periodo;Y\n2020;1\n", "a.csv")
    monkeypatch.setattr(tabular, "MAX_BYTES", 8 * 1024 * 1024)
    monkeypatch.setattr(tabular, "MAX_ROWS", 3)
    with pytest.raises(TableError, match="filas"):
        read_grid(b"p;Y\n2020;1\n2021;2\n2022;3\n2023;4\n", "a.csv")


def test_xlsx_formulas_are_not_evaluated():
    """Solo se leen los valores guardados (data_only): una fórmula sin valor en caché queda vacía."""
    rows = [("Año", "Y", "Z"), (2020, 1, "=B2*2"), (2021, 2, "=B3*2")]
    t = read_table(xlsx_bytes(rows), "f.xlsx")
    assert t.columns == ["Y"] and t.values[0] == [1.0, 2.0]
