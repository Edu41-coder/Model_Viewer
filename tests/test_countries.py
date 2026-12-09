"""Etapa 13.1 (D-31): registro de paquetes de país (engine/countries/registry.py)."""
import json
import shutil
from pathlib import Path

import pytest

from engine.countries import registry
from engine.countries.registry import CountryError
from engine.potential import data
from engine.potential.api import run

FROZEN = Path(__file__).resolve().parent / "fixtures" / "countries"
CSV = "# titulo: prueba\n# frecuencia: anual\n# sintetico: no\nperiodo,Y\n2000,100\n2001,103\n2002,105\n"


def meta(iso3="TST", **kw):
    m = {"schema_version": 1, "iso3": iso3, "name": "Testlandia",
         "currency": {"code": "TST", "symbol": "T$", "units": "millones de T$"},
         "S_nominal": 3.5, "regime": {"current": "flexible"}, "default_dataset": "anual"}
    m.update(kw)
    return m


@pytest.fixture
def root(tmp_path, monkeypatch):
    """Registro propio, con la copia congelada de Bolivia, para poder escribir y borrar."""
    r = tmp_path / "countries"
    shutil.copytree(FROZEN, r)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(r))
    return r


def test_frozen_bolivia_is_listed():
    cs = registry.list_countries()
    assert [c["iso3"] for c in cs] == ["BOL"]
    bol = cs[0]
    assert bol["name"] == "Bolivia" and bol["default_dataset"] == "anual"
    assert bol["datasets"] == ["anual", "anual_con_proyecciones", "trimestral"]
    assert registry.check_country_meta(registry.read_country("BOL")) == []
    ids = data.list_datasets()
    assert ids[0] == "countries/BOL/anual"                  # serie por defecto delante
    assert ids[-1].startswith("samples/")                   # ejemplos al final


def test_dataset_describes_its_country():
    d = data.load_dataset("countries/BOL/anual").describe()
    assert d["country"] == {"iso3": "BOL", "name": "Bolivia"} and not d["synthetic"]
    assert data.load_dataset("samples/synthetic_bolivia_like").describe()["country"] is None


@pytest.mark.parametrize("bad", ["bolivia/bolivia_anual", "countries/BOL/../BOL/anual",
                                 "countries/bol/anual", "countries/BOL/Anual", "countries/XYZ/anual",
                                 "countries/BOL/anual.csv", "/etc/passwd", "samples/../x", None, 3])
def test_unknown_or_malicious_ids_rejected(bad):
    with pytest.raises(KeyError):
        data.load_dataset(bad)


@pytest.mark.parametrize("bad", ["bol", "BO", "BOLI", "../X", "B/L", "", None])
def test_bad_iso3_rejected(bad):
    with pytest.raises(CountryError):
        registry.country_dir(bad)


def test_write_read_list_delete(root):
    registry.write_country("TST", meta(), {"anual.csv": CSV})
    assert registry.exists("TST")
    assert registry.read_country("TST")["name"] == "Testlandia"
    assert [c["iso3"] for c in registry.list_countries()] == ["BOL", "TST"]
    assert "countries/TST/anual" in data.list_datasets()
    assert data.load_dataset("countries/TST/anual").columns["Y"].tolist() == [100, 103, 105]
    with pytest.raises(CountryError):                       # no se sobrescribe sin replace
        registry.write_country("TST", meta(), {"anual.csv": CSV})
    registry.write_country("TST", meta(name="Testlandia 2"), {"anual.csv": CSV}, replace=True)
    assert registry.read_country("TST")["name"] == "Testlandia 2"
    freed = registry.delete_country("TST")
    assert freed > 0 and not (root / "TST").exists()
    assert [p.name for p in root.iterdir()] == ["BOL"]      # sin restos temporales


def test_write_rejects_bad_packages(root):
    with pytest.raises(CountryError, match="S_nominal"):
        registry.write_country("TST", meta(S_nominal=-1), {"anual.csv": CSV})
    with pytest.raises(CountryError, match="no coincide"):
        registry.write_country("TST", meta(iso3="ABC"), {"anual.csv": CSV})
    with pytest.raises(CountryError, match="por defecto"):
        registry.write_country("TST", meta(default_dataset="trimestral"), {"anual.csv": CSV})
    for fname in ("../x.csv", "a.txt", "Anual.csv", "country.json", "x/anual.csv", "noext"):
        with pytest.raises(CountryError):
            registry.write_country("TST", meta(), {"anual.csv": CSV, fname: CSV})
    with pytest.raises(CountryError, match="desconocidos"):
        registry.write_country("TST", meta(extra=1), {"anual.csv": CSV})
    assert not (root / "TST").exists()
    assert [p.name for p in root.iterdir()] == ["BOL"]


def test_damaged_package_not_listed(root):
    (root / "BAD").mkdir()
    (root / "BAD" / "country.json").write_text("{no es json", encoding="utf-8")
    (root / "lower").mkdir()
    assert [c["iso3"] for c in registry.list_countries()] == ["BOL"]


def test_symlinked_package_rejected(root, tmp_path):
    outside = tmp_path / "fuera"
    shutil.copytree(root / "BOL", outside)
    (root / "SYM").symlink_to(outside)
    assert "SYM" not in [c["iso3"] for c in registry.list_countries()]
    with pytest.raises(CountryError):
        registry.read_country("SYM")


def test_delete_bolivia_falls_back_to_synthetic(root):
    """D-31: se puede borrar Bolivia de verdad; quedan solo los datos sintéticos de ejemplo."""
    registry.delete_country("BOL")
    assert registry.list_countries() == []
    ids = data.list_datasets()
    assert ids and all(i.startswith("samples/") for i in ids)
    with pytest.raises(KeyError):
        data.load_dataset("countries/BOL/anual")
    ds = run({"route": "datasets"})["datasets"]
    assert ds and all(d["synthetic"] for d in ds)


def test_bolivia_can_be_restored_from_frozen_download(root):
    from engine.tools import fetch_bolivia as fb
    before = {p.name: p.read_bytes() for p in (root / "BOL").iterdir()}
    registry.delete_country("BOL")
    assert fb.build(raw=fb.latest_raw(fb.RAW_FROZEN)) == 0
    assert not (root / "BOL" / "calibration.json").exists()   # 13.4: se regenera aparte
    from engine.countries.calibrate import calibrate_saved
    calibrate_saved("BOL")
    after = {p.name: p.read_bytes() for p in (root / "BOL").iterdir()}
    assert json.loads(after.pop("validation.json"))["ok"]      # build rehace el informe (D-36)
    assert after == before
    assert json.loads(after["country.json"])["iso3"] == "BOL"
