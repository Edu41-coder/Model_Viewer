"""Etapa 13.5 (D-31): API de los paquetes de país (engine/countries/api.py y engine.cli countries)."""
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from engine.countries import registry
from engine.countries.api import ApiError, run, set_header
from engine.countries.registry import CountryError
from engine.model.params import preset_ids
from engine.tools import fetch_bolivia as fb
from engine.tools import fetch_country as fc

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
ANUAL = (FIX / "countries" / "BOL" / "anual.csv").read_text(encoding="utf-8")


def strip_header(text):
    return "\n".join(ln for ln in text.splitlines() if not ln.startswith("#")) + "\n"


GOOD = strip_header(ANUAL)          # datos de Bolivia sin cabecera, como un CSV «de usuario»


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "countries"
    shutil.copytree(FIX / "countries", r)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(r))
    monkeypatch.setattr(fc, "CACHE", tmp_path / "cache")
    return r


def upload(iso3="TST", name="Testlandia", text=GOOD, **kw):
    return run({"action": "upload", "iso3": iso3, "name": name,
                "files": [{"name": "datos.csv", "text": text}], **kw})


def complete(token, **meta):
    return run({"action": "update", "token": token,
                "meta": {"pi_star": 0.04, **meta},
                "headers": {"anual.csv": {"fuente": "prueba", "unidades": "millones"}}})


def test_list_and_template(root):
    r = run({"action": "list"})
    assert [c["iso3"] for c in r["countries"]] == ["BOL"]
    assert r["countries"][0]["preset_id"] == "bolivia" and r["storage_bytes"] > 0
    t = run({"action": "template"})
    assert "periodo,Y" in t["csv"] and "Y" in t["columns"]


def test_upload_update_validate_save(root):
    r = upload()
    assert r["added"] == {"datos.csv": "anual.csv"} and not r["exists"]
    assert r["meta"]["S_nominal"] == pytest.approx(6.96, abs=0.1)   # columna S
    assert r["meta"]["alpha_suggested"] == pytest.approx(0.489, abs=1e-3)
    assert r["meta"]["start_suggested"] == "1988"
    assert not r["validation"]["ok"]                                 # falta fuente y unidades
    with pytest.raises(ApiError, match="errores"):
        run({"action": "save", "token": r["token"]})
    r = complete(r["token"], kalman_phillips=False)
    assert r["validation"]["ok"]
    v = run({"action": "validate", "token": r["token"], "calibrate": True})
    assert v["calibration"]["id"] == "country_tst"
    s = run({"action": "save", "token": r["token"], "calibrate": True})
    assert s["calibration"]["id"] == "country_tst" and "country_tst" in preset_ids()
    assert (root / "TST" / "validation.json").is_file()
    head = (root / "TST" / "anual.csv").read_text(encoding="utf-8")
    assert "# fuente: prueba" in head and "# kalman_phillips: no" in head   # sync_header
    g = run({"action": "get", "iso3": "TST"})
    assert g["has_calibration"] and g["validation"]["ok"]
    with pytest.raises(CountryError, match="ya no existe"):
        run({"action": "validate", "token": r["token"]})


def test_save_requires_replace_and_can_delete_current(root):
    r = upload(iso3="BOL", name="Bolivia bis")
    complete(r["token"])
    with pytest.raises(ApiError, match="sustituirlos"):
        run({"action": "save", "token": r["token"]})
    r2 = upload()
    complete(r2["token"])
    s = run({"action": "save", "token": r2["token"], "delete_current": "BOL"})
    assert s["deleted"]["iso3"] == "BOL" and not registry.exists("BOL")
    assert [c["iso3"] for c in s["list"]["countries"]] == ["TST"]
    assert "bolivia" not in preset_ids()
    run({"action": "discard", "token": r["token"]})


def test_upload_second_file_into_draft(root):
    r = upload()
    q = (FIX / "countries" / "BOL" / "trimestral.csv").read_text(encoding="utf-8")
    r = run({"action": "upload", "token": r["token"],
             "files": [{"name": "trim.csv", "text": q}]})
    assert r["added"] == {"trim.csv": "trimestral.csv"}
    assert set(r["files"]) == {"anual.csv", "trimestral.csv"}
    assert r["meta"]["breaks"] == {"anual": [], "trimestral": []}


def test_upload_errors(root):
    r = upload(text="periodo;Y\n2000;1,5\n2001;1,6\n")
    assert {i["code"] for i in r["validation"]["items"]} >= {"separator"}
    with pytest.raises(ApiError, match="máximo"):
        run({"action": "upload", "iso3": "TST", "files": [{"name": "a", "text": GOOD}] * 5})
    with pytest.raises(CountryError):
        upload(iso3="../x")
    with pytest.raises(ApiError, match="texto"):
        run({"action": "upload", "iso3": "TST", "files": [{"name": "a", "text": 3}]})
    with pytest.raises(CountryError):
        run({"action": "upload", "iso3": "TST",
             "files": [{"name": "a", "text": GOOD, "dataset": "../evil"}]})
    with pytest.raises(ApiError, match="no editable"):
        run({"action": "update", "token": r["token"], "meta": {"iso3": "BOL"}})
    with pytest.raises(ApiError, match="no permitida"):
        run({"action": "update", "token": r["token"], "headers": {"anual.csv": {"x;rm": "1"}}})
    with pytest.raises(ApiError, match="desconocido"):
        run({"action": "update", "token": r["token"], "headers": {"../a.csv": {"fuente": "x"}}})
    with pytest.raises(ApiError, match="desconocida"):
        run({"action": "borrar_todo"})


def test_bom_and_crlf_accepted(root):
    r = upload(text="﻿# fuente: x\r\n# unidades: y\r\n" + GOOD.replace("\n", "\r\n"))
    assert r["validation"]["ok"]


def test_set_header():
    t = set_header("# fuente: a\nperiodo,Y\n2000,1\n", {"fuente": "b\nc", "unidades": "u"})
    assert t == "# fuente: b c\n# unidades: u\nperiodo,Y\n2000,1\n"


def test_export_and_reimport_package(root):
    z = run({"action": "export", "iso3": "BOL"})
    assert z["filename"].startswith("pais_BOL_")
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(z["zip_b64"]))).namelist()
    assert {"country.json", "anual.csv", "calibration.json"} <= set(names)
    run({"action": "delete", "iso3": "BOL"})
    r = run({"action": "upload_package", "zip_b64": z["zip_b64"]})
    assert r["validation"]["ok"] and r["meta"]["iso3"] == "BOL"
    run({"action": "save", "token": r["token"]})
    assert registry.exists("BOL") and "bolivia" in preset_ids()   # con su calibración
    for n in ("anual.csv", "anual_con_proyecciones.csv", "trimestral.csv", "country.json",
              "calibration.json"):                                 # ida y vuelta sin cambios
        assert (root / "BOL" / n).read_bytes() == (FIX / "countries" / "BOL" / n).read_bytes(), n


@pytest.mark.parametrize("name", ["../x.csv", "sub/anual.csv", "evil.sh", "/etc/passwd"])
def test_malicious_zip_rejected(root, name):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("country.json", json.dumps(registry.read_country("BOL")))
        zf.writestr(name, "x")
    with pytest.raises(ApiError, match="no permitido"):
        run({"action": "upload_package", "zip_b64": base64.b64encode(buf.getvalue()).decode()})
    with pytest.raises(ApiError):
        run({"action": "upload_package", "zip_b64": "no es base64!"})


def test_delete_purges_downloads(root, tmp_path):
    raw = fc.CACHE / "raw" / "BOL" / "2026-12-06"
    raw.mkdir(parents=True)
    (raw / "manifest.json").write_text("{}", encoding="utf-8")
    r = run({"action": "delete", "iso3": "BOL"})
    assert r["freed_bytes"] > 50000 and not (fc.CACHE / "raw" / "BOL").exists()
    assert r["list"]["countries"] == []
    with pytest.raises(CountryError):
        run({"action": "delete", "iso3": "BOL"})


def test_calibrate_and_remove(root):
    r = run({"action": "calibrate", "iso3": "BOL"})
    assert r["calibration"]["id"] == "bolivia" and r["validation"]["ok"]
    assert run({"action": "remove_calibration", "iso3": "BOL"})["removed"]
    assert "bolivia" not in preset_ids()


def test_download_action(root, monkeypatch, tmp_path):
    src = fb.latest_raw(fb.RAW_FROZEN)
    raw = tmp_path / "raw"
    shutil.copytree(src, raw)
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    man.update({"iso3": "BOL", "failed": [], "pwt": {"path": str(FIX / "pwt110_bol.json"),
                                                      "sha256": "x"}})
    (raw / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    monkeypatch.setattr(fc, "download", lambda iso3, date=None, force=False: raw)
    r = run({"action": "download", "iso3": "bol"})                 # minúsculas: se normaliza
    assert r["exists"] and r["validation"]["ok"] and "suggestions" in r["extra"]

    def fail(*a, **k):
        raise fc.FetchError("sin conexión")
    monkeypatch.setattr(fc, "download", fail)
    with pytest.raises(ApiError, match="sin conexión"):
        run({"action": "download", "iso3": "PER"})


def test_cache_action(root):
    (fc.CACHE / "pwt").mkdir(parents=True)
    (fc.CACHE / "pwt" / "x.json").write_text("1234", encoding="utf-8")
    assert run({"action": "cache"})["bytes"] == 4
    assert run({"action": "cache", "clear": True})["bytes"] == 0


def test_cli_contract(root):
    env = {**os.environ, "MV_COUNTRIES_DIR": str(root)}
    for req, ok in (({"action": "list"}, True), ({"action": "nada"}, False),
                    ({"action": "get", "iso3": "ZZZ"}, False)):
        p = subprocess.run([sys.executable, "-I", "-m", "engine.cli", "countries"], cwd=ROOT,
                           input=json.dumps(req), capture_output=True, text=True, env=env)
        out = json.loads(p.stdout)
        assert out["ok"] is ok
        if not ok:
            assert "Error" not in out["error"]                      # mensaje para el usuario


def test_recalibrate_with_rbar_choice_and_back(root):
    frozen = (FIX / "countries" / "BOL" / "calibration.json").read_bytes()
    r = run({"action": "calibrate", "iso3": "BOL", "r_bar_source": "manual", "r_bar_manual": 0.03})
    assert r["calibration"]["r_bar"]["value"] == 0.03 and r["calibration"]["r_bar"]["used"] == "manual"
    assert r["calibration"]["r_bar"]["options"]["lending"]["n"] > 0
    assert registry.read_country("BOL")["r_bar_manual"] == 0.03
    r = run({"action": "calibrate", "iso3": "BOL", "r_bar_source": "implied"})
    assert "r_bar_manual" not in registry.read_country("BOL")       # se quita al cambiar
    with pytest.raises(CountryError, match="r_bar_source"):
        run({"action": "calibrate", "iso3": "BOL", "r_bar_source": "otra"})
    run({"action": "calibrate", "iso3": "BOL", "r_bar_source": None})  # vuelve a D-25
    assert (root / "BOL" / "calibration.json").read_bytes() == frozen
    assert "r_bar_source" not in registry.read_country("BOL")


def test_new_drafts_default_to_auto(root):
    r = upload()
    assert r["meta"]["r_bar_source"] == "auto"
    assert "Automática" in r["extra"]["suggestions"]["r_bar_source"]
    r = complete(r["token"])
    v = run({"action": "validate", "token": r["token"], "calibrate": True})
    rb = v["calibration"]["r_bar"]
    assert rb["requested"] == "auto" and rb["used"] == "deposit" and rb["options"]["implied"]["value"]
    r = run({"action": "update", "token": r["token"], "meta": {"r_bar_source": "lending"}})
    assert r["meta"]["r_bar_source"] == "lending"


def test_rate_options_action(root):
    r = run({"action": "rate_options", "iso3": "BOL"})            # Bolivia: tabla calculada aparte
    rb = r["r_bar"]
    assert r["current"] == "lending" and rb["used"] == "lending" and r["has_calibration"]
    assert rb["options"]["lending"]["value"] == pytest.approx(rb["value"])
    assert rb["options"]["policy"]["n"] == 0 and rb["options"]["deposit"]["n"] == 20
    assert rb["options"]["implied"]["psi_ss"] == pytest.approx(rb["psi_data"])
    run({"action": "remove_calibration", "iso3": "BOL"})
    r2 = run({"action": "rate_options", "iso3": "BOL"})           # sin calibración: calcula sin escribir
    assert not r2["has_calibration"] and not (root / "BOL" / "calibration.json").exists()
    assert r2["r_bar"]["options"]["deposit"]["value"] == pytest.approx(rb["options"]["deposit"]["value"])
    run({"action": "calibrate", "iso3": "BOL", "r_bar_source": "lending"})   # BOL: sin campo
    assert "r_bar_source" not in registry.read_country("BOL")
    with pytest.raises(ApiError):
        run({"action": "rate_options", "iso3": "ZZZ"})


def test_upload_euro_country_csv(root):
    r = upload(iso3="ESP", name=None)
    assert r["meta"]["regime"]["current"] == "fixed" and r["meta"]["breaks"]["anual"] == ["1999"]
    assert "BCE" in r["extra"]["suggestions"]["regime"]
    r = upload()                                               # TST: sin cambios
    assert r["meta"]["regime"] == {"current": "flexible"} and r["meta"]["breaks"]["anual"] == []


# --------------------------------------------------------------------------- D-33 (a): mensuales

def monthly_from_quarterly(text):
    """Serie mensual sintética a partir de la trimestral de Bolivia: Y/3 en cada mes."""
    out = ["periodo,Y"]
    for ln in strip_header(text).splitlines()[1:]:
        p, y = ln.split(",")[:2]
        year, q = p.split("Q")
        for k in range(3):
            out.append(f"{year}-{3 * (int(q) - 1) + k + 1:02d},{float(y) / 3!r}")
    return "\n".join(out) + "\n"


def test_upload_monthly_csv_is_aggregated(root):
    trim = (FIX / "countries" / "BOL" / "trimestral.csv").read_text(encoding="utf-8")
    mens = monthly_from_quarterly(trim)
    r = upload()
    tok = r["token"]
    r = run({"action": "upload", "token": tok, "files": [{"name": "mensual.csv", "text": mens}]})
    assert r["added"] == {"mensual.csv": "trimestral.csv"}
    a = r["aggregated"]["mensual.csv"]
    assert a["flows"] == "sum" and a["summary"]["quarters"] == a["summary"]["months"] // 3
    assert r["extra"]["aggregations"]["trimestral.csv"]["source"] == "mensual.csv"
    assert r["files"]["trimestral.csv"]["frequency"] == "trimestral"
    assert "trimestral" in r["meta"]["breaks"]
    _, files, _ = registry.read_staging(tok)
    q = files["trimestral.csv"]
    first_y = float(strip_header(q).splitlines()[1].split(",")[1])
    orig_y = float(strip_header(trim).splitlines()[1].split(",")[1])    # 1990Q1 desde D-36
    assert first_y == pytest.approx(orig_y, rel=1e-9)                  # suma de los tres meses
    # otra regla para los flujos, sobre la misma serie (no crea trimestral_2)
    r = run({"action": "upload", "token": tok, "files": [{"name": "mensual.csv", "text": mens,
                                                          "flows": "mean",
                                                          "dataset": "trimestral"}]})
    assert sorted(r["files"]) == ["anual.csv", "trimestral.csv"]
    assert r["extra"]["aggregations"]["trimestral.csv"]["flows"] == "mean"
    _, files, _ = registry.read_staging(tok)
    assert float(strip_header(files["trimestral.csv"]).splitlines()[1].split(",")[1]) \
        == pytest.approx(orig_y / 3, rel=1e-9)
    # una serie no mensual en su lugar borra el resumen
    r = run({"action": "upload", "token": tok, "files": [{"name": "t.csv", "text": strip_header(trim),
                                                          "dataset": "trimestral"}]})
    assert "trimestral.csv" not in r["extra"]["aggregations"] and r["aggregated"] == {}


def test_upload_monthly_saved_with_header(root):
    mens = monthly_from_quarterly((FIX / "countries" / "BOL" / "trimestral.csv")
                                  .read_text(encoding="utf-8"))
    r = run({"action": "upload", "iso3": "TST", "name": "Testlandia",
             "files": [{"name": "datos.csv", "text": GOOD}, {"name": "m.csv", "text": mens}]})
    assert r["added"] == {"datos.csv": "anual.csv", "m.csv": "trimestral.csv"}
    r = run({"action": "update", "token": r["token"], "meta": {"pi_star": 0.04},
             "headers": {n: {"fuente": "prueba", "unidades": "millones"}
                         for n in ("anual.csv", "trimestral.csv")}})
    assert r["validation"]["ok"], [i for i in r["validation"]["items"] if i["level"] == "error"]
    info = [i for i in r["validation"]["items"] if i["code"] == "from_monthly"]
    assert len(info) == 1 and info[0]["file"] == "trimestral.csv" and "suma: Y" in info[0]["message"]
    run({"action": "save", "token": r["token"]})
    head = (root / "TST" / "trimestral.csv").read_text(encoding="utf-8")
    assert "# agregado_de: mensual" in head and "# agregacion: suma: Y" in head


def test_upload_monthly_errors(root):
    with pytest.raises(ApiError, match="m.csv: Meses repetidos"):
        run({"action": "upload", "iso3": "TST", "files": [
            {"name": "m.csv", "text": "periodo,Y\n2015-01,1\n2015-01,2\n2015-02,1\n2015-03,1\n"}]})
    with pytest.raises(ApiError, match="no válida"):
        run({"action": "upload", "iso3": "TST", "files": [
            {"name": "m.csv", "text": "periodo,Y\n2015-01,1\n2015-02,1\n2015-03,1\n",
             "flows": "median"}]})
