"""Etapa 13.3 (D-31): descarga por ISO3, borrador en el área provisional y cabeceras.

Sin conexión: la «descarga» es la copia congelada de Bolivia (tests/fixtures/bolivia_raw) y la
PWT es el extracto de Bolivia (tests/fixtures/pwt110_bol.json), con el formato de la caché."""
import json
import os
import shutil
import time
from pathlib import Path

import pytest

from engine.countries import registry
from engine.countries.package import sync_header
from engine.countries.registry import CountryError
from engine.potential.data import parse_csv
from engine.tools import fetch_bolivia as fb
from engine.tools import fetch_country as fc

FIX = Path(__file__).resolve().parent / "fixtures"
PWT_BOL = FIX / "pwt110_bol.json"


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "countries"
    shutil.copytree(FIX / "countries", r)
    monkeypatch.setenv("MV_COUNTRIES_DIR", str(r))
    return r


@pytest.fixture
def raw(tmp_path):
    """Descarga «de otro país» simulada con la de Bolivia, con el manifest de fetch_country."""
    src = fb.latest_raw(fb.RAW_FROZEN)
    dst = tmp_path / "raw" / "BOL" / src.name
    shutil.copytree(src, dst)
    man = json.loads((dst / "manifest.json").read_text(encoding="utf-8"))
    man.update({"iso3": "BOL", "failed": [], "pwt": {"path": str(PWT_BOL), "sha256": "x"}})
    (dst / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    return dst


def _data_rows(text):
    return [ln for ln in text.splitlines() if not ln.startswith("#")]


def test_pwt_extract_matches_xlsx():
    raw = fb.latest_raw(fb.RAW_FROZEN)
    assert fb.read_pwt(raw, "BOL", PWT_BOL) == fb.read_pwt(raw)


def test_build_reproduces_bolivia_numbers(raw):
    meta, files, extra = fc.build(raw)
    frozen = fb.latest_raw(fb.RAW_FROZEN)
    assert _data_rows(files["anual.csv"]) == _data_rows(fb.build_annual(frozen, False))
    assert _data_rows(files["anual_con_proyecciones.csv"]) == \
        _data_rows(fb.build_annual(frozen, True))
    assert meta["name"] == "Bolivia" and meta["currency"]["code"] == "BOB"
    assert meta["alpha_suggested"] == 0.489                   # = D-24
    assert meta["start_suggested"] == "1988"                  # inflación > 40 % hasta 1986
    assert meta["pi_star"] == pytest.approx(0.05, abs=0.02)   # WEO, último año
    assert meta["S_nominal"] == pytest.approx(6.96, abs=0.1)  # último dato del WDI (tipo fijo)
    assert "base_year" not in meta                            # sin PIB corriente en la copia
    assert any("corrientes" in m for m in extra["missing"])
    assert registry.check_country_meta(meta) == []
    ds = parse_csv(files["anual.csv"])
    assert ds.meta["kalman_phillips"] == "si" and ds.meta["inicio_sugerido"].startswith("1988")


def test_suggested_start():
    assert fc.suggested_start({1990: 7000.0, 1993: 48.0, 1994: 23.0}, 1960)[0] == 1995
    assert fc.suggested_start({2000: 3.0}, 1960) == (1960, "1960 (primer año con PIB)")


def test_base_year(tmp_path):
    wb = tmp_path / "worldbank"
    wb.mkdir()
    rows = lambda vals: json.dumps([{}, [{"date": str(y), "value": v} for y, v in vals.items()]])
    (wb / "NY.GDP.MKTP.KN.json").write_text(rows({2006: 90.0, 2007: 100.0, 2008: 105.0}))
    (wb / "NY.GDP.MKTP.CN.json").write_text(rows({2006: 80.0, 2007: 100.2, 2008: 120.0}))
    assert fc.base_year(tmp_path) == 2007


@pytest.mark.parametrize("payload, match", [
    (b'[{"message":[{"id":"120","key":"Invalid value"}]}]', "no reconoce"),
    (b'[{"page":1},[{"date":"2000","value":null}]]', "no tiene el PIB"),
    (b"<html>", "no válida"),
])
def test_download_errors(monkeypatch, tmp_path, payload, match):
    monkeypatch.setattr(fc, "CACHE", tmp_path)
    monkeypatch.setattr(fb, "_get", lambda url, **kw: payload)
    with pytest.raises(fc.FetchError, match=match):
        fc.download("XYZ")


def test_download_without_connection(monkeypatch, tmp_path):
    monkeypatch.setattr(fc, "CACHE", tmp_path)

    def boom(url, **kw):
        raise RuntimeError("sin red")
    monkeypatch.setattr(fb, "_get", boom)
    with pytest.raises(fc.FetchError, match="conexión"):
        fc.download("PER")


def test_download_rejects_bad_code_before_network(monkeypatch):
    monkeypatch.setattr(fb, "_get", lambda *a, **k: pytest.fail("no debe conectarse"))
    for bad in ("per", "PE", "../X", "PERU"):
        with pytest.raises(CountryError):
            fc.download(bad)


def test_import_to_staging_and_commit(root, raw, monkeypatch):
    monkeypatch.setattr(fc, "download", lambda iso3, date=None, force=False: raw)
    registry.delete_country("BOL")
    r = fc.import_country("BOL")
    assert r["validation"]["ok"] and not r["exists"]
    assert not registry.exists("BOL")                         # aún no se ha guardado
    meta, files, extra = registry.read_staging(r["token"])
    assert set(files) == {"anual.csv", "anual_con_proyecciones.csv"}
    assert extra["validation"]["counts"] == r["validation"]["counts"]
    path = registry.commit_staging(r["token"])
    assert path == root / "BOL" and registry.exists("BOL")
    with pytest.raises(CountryError, match="ya no existe"):
        registry.read_staging(r["token"])
    assert not any((root / registry.STAGING).iterdir())


def test_staging_lifecycle(root):
    meta = {"iso3": "TST", "name": "Borrador"}
    tok = registry.create_staging(meta, {"anual.csv": "periodo,Y\n2000,1\n"})
    m, f, _ = registry.read_staging(tok)
    assert m == meta and f == {"anual.csv": "periodo,Y\n2000,1\n"}
    registry.update_staging(tok, meta={**meta, "name": "Otro"}, files={"trimestral.csv": "x"})
    m, f, _ = registry.read_staging(tok)
    assert m["name"] == "Otro" and set(f) == {"anual.csv", "trimestral.csv"}
    with pytest.raises(CountryError):                         # esquema incompleto: no se guarda
        registry.commit_staging(tok)
    registry.discard_staging(tok)
    with pytest.raises(CountryError):
        registry.read_staging(tok)
    for bad in ("../BOL", "x" * 32, "ABC", None):
        with pytest.raises(CountryError):
            registry.staging_dir(bad)
    with pytest.raises(CountryError):
        registry.create_staging(meta, {"../evil.csv": "x"})
    assert registry.list_countries()[0]["iso3"] == "BOL"      # el área provisional no se lista


def test_staging_cleanup(root):
    tok = registry.create_staging({}, {})
    old = time.time() - 2 * registry.STAGING_TTL
    os.utime(registry.staging_dir(tok), (old, old))
    assert registry.cleanup_staging() == 1
    assert not registry.staging_dir(tok).exists()
    tok = registry.create_staging({}, {})
    os.utime(registry.staging_dir(tok), (old, old))
    keep = registry.create_staging({}, {})                    # cada importación limpia lo viejo
    assert registry.staging_dir(keep).is_dir() and not registry.staging_dir(tok).exists()


def test_sync_header_keeps_bolivia_and_rewrites_changes():
    text = (FIX / "countries" / "BOL" / "anual.csv").read_text(encoding="utf-8")
    meta = registry.read_country("BOL")
    assert sync_header(text, meta) == text                    # coherente: no cambia nada
    new = sync_header(text, {**meta, "breaks": {"anual": ["2012"]}, "kalman_phillips": True,
                             "alpha_suggested": 0.35})
    ds = parse_csv(new)
    assert ds.meta["rupturas"] == "2012" and ds.meta["kalman_phillips"] == "si"
    assert ds.meta["alpha_sugerido"] == "0.35"
    assert _data_rows(new) == _data_rows(text)
    gone = parse_csv(sync_header(text, {**meta, "breaks": {"anual": []}}))
    assert "rupturas" not in gone.meta


# --------------------------------------------------------------------------- D-32: BIS
BIS_PE = FIX / "bis_cbpol_PE.csv"         # respuesta real del BIS para Perú (8-dic-2026)


def _with_bis(raw, files, iso3=None):
    """Añade a una descarga los CSV del BIS ({"own"|"euro": (nombre, bytes)})."""
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    (raw / "bis").mkdir(exist_ok=True)
    man["bis"] = {"iso2": "XX", "files": {}, "absent": []}
    for kind, (name, data) in files.items():
        (raw / "bis" / name).write_bytes(data)
        man["bis"]["files"][kind] = f"bis/{name}"
    if iso3:
        man["iso3"] = iso3
    (raw / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    return raw


def _bis_csv(rows):
    """CSV mínimo con el formato del BIS (solo para pruebas)."""
    return ("FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\n"
            + "".join(f"M,XX,{p},{v}\n" for p, v in rows)).encode()


def test_bis_annual_mean(raw):
    _with_bis(raw, {"own": ("WS_CBPOL_M_PE.csv", BIS_PE.read_bytes())})
    pol = fc.read_bis(raw, "PER")
    assert 2003 not in pol                         # sep–dic 2003: menos de 6 meses
    assert min(pol) == 2004
    assert pol[2010] == pytest.approx(2.0625)
    monthly = fc._bis_monthly(BIS_PE.read_bytes())
    assert pol[2024] == pytest.approx(sum(monthly[2024]) / 12)


def test_bis_euro_area_from_join_year(raw):
    own = _bis_csv([(f"{y}-{m:02d}", 5.0) for y in (1997, 1998) for m in range(1, 13)])
    xm = _bis_csv([(f"{y}-{m:02d}", 3.0) for y in (1998, 1999, 2000) for m in range(1, 13)])
    _with_bis(raw, {"own": ("WS_CBPOL_M_ES.csv", own), "euro": ("WS_CBPOL_M_XM.csv", xm)})
    assert fc.read_bis(raw, "ESP") == {1997: 5.0, 1998: 5.0, 1999: 3.0, 2000: 3.0}
    assert fc.read_bis(raw, "PER") == {1997: 5.0, 1998: 5.0}     # fuera del euro: solo la propia


def test_build_adds_policy_rate_column(raw):
    base_meta, base_files, base_extra = fc.build(raw)
    assert "i_pol" not in base_files["anual.csv"]          # sin BIS: sin columna (Bolivia)
    assert base_extra["policy_rate"] is None
    assert any("BIS" in m for m in base_extra["missing"])
    _with_bis(raw, {"own": ("WS_CBPOL_M_PE.csv", BIS_PE.read_bytes())})
    meta, files, extra = fc.build(raw)
    for name in ("anual.csv", "anual_con_proyecciones.csv"):
        ds = parse_csv(files[name], name)
        cols = list(ds.columns)
        assert cols[cols.index("i_pasiva") + 1] == "i_pol"
        k = list(ds.periods).index("2010")
        assert ds.columns["i_pol"][k] == pytest.approx(0.020625)
        # el resto de columnas no cambia
        old = parse_csv(base_files[name], name)
        for c in old.columns:
            assert list(map(str, old.columns[c])) == list(map(str, ds.columns[c])), c
    assert extra["policy_rate"][0] == 2004 and "BIS" in meta["sources"]
    assert not any("BIS" in m for m in extra["missing"])
    head = [ln for ln in files["anual.csv"].splitlines() if ln.startswith("#")]
    assert any("WS_CBPOL" in ln for ln in head) and any("i_pol = tasa de política" in ln for ln in head)


def test_fetch_bis_404_and_errors(monkeypatch):
    import urllib.error
    calls = []

    def not_found(req, timeout):
        calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
    monkeypatch.setattr(fc.urllib.request, "urlopen", not_found)
    assert fc.fetch_bis("BO") is None and len(calls) == 1     # 404: sin reintentos
    assert "M.BO?" in calls[0]
    monkeypatch.setattr(fc.time, "sleep", lambda s: None)

    def offline(req, timeout):
        raise urllib.error.URLError("sin red")
    monkeypatch.setattr(fc.urllib.request, "urlopen", offline)
    with pytest.raises(RuntimeError, match="BIS"):
        fc.fetch_bis("PE")
    assert fc.fetch_bis("../x") is None                    # nunca se forma otra URL


def test_download_records_bis(monkeypatch, tmp_path):
    frozen = fb.latest_raw(fb.RAW_FROZEN)

    def fake_get(job):
        source, name, url = job
        p = frozen / source / name
        return source, name, url, (p.read_bytes() if p.is_file() else RuntimeError("no"))
    monkeypatch.setattr(fc, "_get_one", fake_get)
    monkeypatch.setattr(fc, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(fc, "ROOT", tmp_path)
    shutil.copy(PWT_BOL, tmp_path / "pwt.json")
    monkeypatch.setattr(fc, "ensure_pwt", lambda: (tmp_path / "pwt.json", "x"))
    asked = []
    monkeypatch.setattr(fc, "fetch_bis", lambda code: asked.append(code) or None)
    raw = fc.download("BOL", date="2026-12-08")
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    assert asked == ["BO"] and man["bis"] == {"iso2": "BO", "files": {}, "absent": ["BO"]}

    def offline(code):
        raise RuntimeError("sin red")
    monkeypatch.setattr(fc, "fetch_bis", offline)
    raw = fc.download("BOL", date="2026-12-08", force=True)        # sin BIS la descarga sigue
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    assert "bis/WS_CBPOL_M_BO.csv" in man["failed"] and man["bis"]["files"] == {}
    _, _, extra = fc.build(raw)
    assert [m for m in extra["missing"] if "BIS" in m] == [
        m for m in extra["missing"] if "no se pudo descargar" in m] and \
        sum("BIS" in m for m in extra["missing"]) == 1


# --------------------------------------------------------------------------- D-33 (b): euro
def test_euro_suggestions():
    assert fc.euro_suggestions("BOL", {"anual": (1960.0, 2025.0)}) is None
    regime, breaks, sug = fc.euro_suggestions("ESP", {"anual": (1960.0, 2025.0),
                                                      "trimestral": (2017.0, 2025.25)})
    assert regime["current"] == "fixed" and regime["since"] == "1999-01-01"
    assert breaks == {"anual": ["1999"]}                       # la trimestral empieza después
    assert "BCE" in sug["regime"] and "breaks_anual" in sug and "breaks_trimestral" not in sug
    _, breaks, _ = fc.euro_suggestions("HRV", {"trimestral": (2015.0, 2025.75)})
    assert breaks == {"trimestral": ["2023Q1"]}


def test_build_euro_country_suggests_fixed_regime(raw):
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    man["iso3"] = "ESP"                                        # descarga de Bolivia «como» España
    (raw / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    meta, files, extra = fc.build(raw)
    assert meta["name"] == "España" and meta["regime"]["current"] == "fixed"
    assert meta["breaks"] == {"anual": ["1999"]}
    assert "# rupturas: 1999" in files["anual.csv"]
    assert "zona del euro" in meta["regime"]["note"]
    assert "BCE" in extra["suggestions"]["regime"]
