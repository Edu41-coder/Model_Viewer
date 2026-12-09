"""API del importador general de datos (D-35, etapa 16.4)."""
import base64
import shutil
from pathlib import Path

import pytest

from engine.countries import registry
from engine.countries.api import ApiError, run
from engine.countries.merge import strip_imports
from engine.potential.data import parse_csv

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
INE = FIX / "fuentes" / "ine_bol_pib_gasto_corrientes.xlsx"
TRIM = (FIX / "countries" / "BOL" / "trimestral.csv").read_text(encoding="utf-8")


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "countries"
    shutil.copytree(FIX / "countries", r)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(r))
    return r


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def base_req(**kw):
    return {"file_b64": b64(INE.read_bytes()), "filename": "020201.xlsx", **kw}


def bcb_csv():
    rows = ["Banco Central de Bolivia: tasas de interés (en %)", "Mes;Tasa activa;Tasa pasiva"]
    for k in range(48):                                    # 2021-01 … 2024-12
        y, m = 2021 + k // 12, k % 12 + 1
        rows.append(f"{m:02d}/{y};{8 + 0.01 * k:.2f};{2 + 0.01 * k:.2f}".replace(".", ","))
    return "\n".join(rows).encode("cp1252")


def test_inspect(root):
    r = run({"action": "import_inspect", **base_req()})
    assert r["table"]["sheets"] == ["02.02.01"] and r["table"]["n_periods"] == 175
    p = r["proposal"]
    assert p["periods"]["frequency"] == "trimestral" and p["periods"]["n_dropped"] == 35
    assert {c["target"] for c in p["columns"]} >= {"Y", "C", "G", "I", "X", "IM"}
    assert "Y" in r["targets"] and "fill" in r["modes"]


def test_inspect_errors(root):
    with pytest.raises(ApiError, match="Falta el fichero"):
        run({"action": "import_inspect"})
    with pytest.raises(ApiError, match="bien codificado"):
        run({"action": "import_inspect", "file_b64": "%%%", "filename": "a.csv"})
    with pytest.raises(ApiError, match="periodos"):
        run({"action": "import_inspect", "file_b64": b64(b"a;b\nx;1\ny;2\n"), "filename": "a.csv"})
    r = run({"action": "import_inspect", "file_b64": b64(b"p;Y\n2024Q1;1\n2024-02;2\n"),
             "filename": "a.csv"})
    assert "mezcla" in r["period_error"] and "proposal" not in r


def test_preview_and_apply_to_saved_bolivia(root):
    mapping = [{"index": 1, "target": "C", "scale": 0.001}, {"index": 6, "target": "Y", "scale": 0.001}]
    req = base_req(iso3="BOL", mapping=mapping, header={"fuente": "INE, cuadro 02.02.01"})
    pv = run({"action": "import_preview", **req})
    assert pv["dataset"] == "trimestral" and not pv["new_series"]
    cols = {c["column"]: c for c in pv["preview"]["columns"]}
    # D-36: la trimestral de Bolivia va de 1990 a 2025; los 140 trimestres del INE son comunes
    assert cols["Y"]["n_overlap"] == 140 and cols["Y"]["n_new_cells"] == 0
    assert cols["Y"]["warnings"] and cols["Y"]["default_mode"] == "skip"   # precios corrientes
    assert not cols["C"]["exists"] and cols["C"]["n_new_cells"] == 140
    assert pv["build"]["frequency"] == "trimestral" and pv["build"]["n"] == 140
    # aplicar sin tocar Y: C rellena; Y no se importa
    r = run({"action": "import_apply", **req, "modes": {"Y": "skip"}})
    assert r["merge"]["columns"]["C"]["cells"] == 140 and r["merge"]["columns"]["Y"]["mode"] == "skip"
    assert (root / "BOL" / "trimestral.csv").read_text(encoding="utf-8") == TRIM   # aún sin guardar
    meta, files, extra = registry.read_staging(r["token"])
    assert "calibration.json" in files and extra["import"]["from_saved"]
    assert strip_imports(files["trimestral.csv"])[0] == TRIM
    s = run({"action": "save", "token": r["token"], "replace": True})
    assert s["iso3"] == "BOL"
    saved = (root / "BOL" / "trimestral.csv").read_text(encoding="utf-8")
    assert "# importado_1: col=C; periodos=1990Q1..2024Q4; modo=fill" in saved
    assert "nota=INE, cuadro 02.02.01" in saved
    assert (root / "BOL" / "calibration.json").is_file()                    # se conserva
    assert parse_csv(saved).columns["Y"][-1] == parse_csv(TRIM).columns["Y"][-1]


def test_apply_new_series_and_monthly(root):
    mapping = [{"index": 6, "target": "Y", "scale": 0.001}]
    req = base_req(iso3="BOL", mapping=mapping, new_series=True, dataset="trimestral_ine1990",
                   header={"fuente": "INE 02.02.01", "unidades": "millones de Bs corrientes"})
    r = run({"action": "import_apply", **req})
    meta, files, _ = registry.read_staging(r["token"])
    ds = parse_csv(files["trimestral_ine1990.csv"])
    assert ds.periods[0] == "1990Q1" and ds.meta["unidades"] == "millones de Bs corrientes"
    assert files["trimestral.csv"] == TRIM and r["validation"]["ok"]
    # CSV mensual del BCB (; y coma decimal, Latin-1) → trimestral, en el borrador
    req2 = {"action": "import_inspect", "file_b64": b64(bcb_csv()), "filename": "tasas.csv"}
    ins = run(req2)
    m2 = [{k: c[k] for k in ("index", "target", "scale", "transform")} for c in ins["proposal"]["columns"]]
    assert [c["target"] for c in m2] == ["i", "i_pasiva"] and m2[0]["scale"] == 0.01
    r2 = run({"action": "import_apply", "token": r["token"], "file_b64": req2["file_b64"],
              "filename": "tasas.csv", "mapping": m2, "header": {"fuente": "BCB"},
              "dataset": "trimestral"})
    assert r2["token"] == r["token"] and r2["merge"]["columns"]["i"]["cells"] == 16
    _, files, extra = registry.read_staging(r["token"])
    t = parse_csv(files["trimestral.csv"])
    k = t.periods.index("2021Q1")
    assert t.columns["i"][k] == pytest.approx(0.0801)
    assert extra["validation"]["ok"]                                        # guardada en el borrador


def test_apply_errors(root):
    req = base_req(iso3="BOL", mapping=[{"index": 6, "target": "Y"}], header={"fuente": "INE"})
    with pytest.raises(ApiError, match="no añade ningún dato"):
        run({"action": "import_apply", **req, "modes": {"Y": "skip"}})
    with pytest.raises(ApiError, match="Escribe la fuente"):
        run({"action": "import_preview", **{**req, "header": {}}})
    with pytest.raises(ApiError, match="Ya hay una serie"):
        run({"action": "import_preview", **req, "new_series": True, "dataset": "trimestral"})
    with pytest.raises(ApiError, match="es anual"):
        run({"action": "import_preview", **req, "dataset": "anual"})
    with pytest.raises(ApiError, match="No hay ningún país"):
        run({"action": "import_preview", **{**req, "iso3": "ZZZ"}})
    with pytest.raises(ApiError, match="Dos columnas"):
        run({"action": "import_preview", **{**req, "mapping": [{"index": 6, "target": "Y"},
                                                               {"index": 1, "target": "Y"}]}})
