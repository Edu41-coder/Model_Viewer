"""Descarga automática de los datos anuales de un país por su código ISO3 (D-31, etapa 13.3).

    .venv/bin/python -m engine.tools.fetch_country PER            descarga y deja un borrador
                                                                   en storage/countries/_staging/
    .venv/bin/python -m engine.tools.fetch_country PER --report   ídem e imprime el informe
    .venv/bin/python -m engine.tools.fetch_country PER --save     guarda el paquete con los valores
                                                                   sugeridos (sin asistente)

Generaliza engine/tools/fetch_bolivia.py (D-24) y usa sus mismas lecturas y construcción:
  - Banco Mundial, WDI (API v2): los mismos indicadores que Bolivia + PIB a precios corrientes
    (NY.GDP.MKTP.CN), que sirve para detectar el año base de la serie en volumen.
  - FMI, WEO (API DataMapper): crecimiento e inflación, con proyecciones.
  - Penn World Table 11.0: un solo fichero para todos los países (5,6 MB), que se guarda UNA vez
    en la caché compartida storage/cache/pwt/ (se puede vaciar; se vuelve a descargar).
  - BIS, tasas de política monetaria (WS_CBPOL, mensual, D-32): columna i_pol (media anual). Si
    el BIS no tiene el país (404: Bolivia, economías dolarizadas…), no hay columna y no es un
    error. En la zona del euro, desde el año de entrada se usa la tasa del BCE (área XM).
Las descargas de cada país van a storage/cache/raw/<ISO3>/<fecha>/ con su manifest.json (URL y
SHA-256). Las series trimestrales no tienen una fuente internacional homogénea: se suben como CSV.

Lo descargado NO se guarda directamente: queda como borrador en el área provisional, con valores
sugeridos a partir de los datos (nombre, moneda, año base, tipo de cambio, α, año de inicio, π*),
para que el asistente de importación los confirme. Las URL son fijas; el único dato variable es
el código ISO3, validado con una expresión regular (y nunca datos personales del usuario).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine.countries import registry
from engine.countries.package import sync_files
from engine.countries.validate import validate_package
from engine.tools import fetch_bolivia as fb

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "storage" / "cache"
PWT_CACHE = CACHE / "pwt" / "pwt110.xlsx"                # original (para el manifest)
PWT_COMPACT = CACHE / "pwt" / "pwt110_paises.json"      # extracto: {ISO3: {año: {…}}}
PWT_META = CACHE / "pwt" / "pwt110.meta.json"
PWT_VARS = ("rnna", "emp", "labsh", "delta", "rtfpna", "rgdpna")

WB_URL = "https://api.worldbank.org/v2/country/{iso3}/indicator/{ind}?format=json&per_page=200&date=1960:2026"
IMF_URL = "https://www.imf.org/external/datamapper/api/v1/{ind}/{iso3}"
WB_INDICATORS = {**fb.WB_INDICATORS,
                 "NY.GDP.MKTP.CN": "PIB, moneda local a precios corrientes (para el año base)"}
REQUIRED = ("NY.GDP.MKTP.KN",)
# D-32: tasas de política monetaria del BIS (código ISO2 del país, que da el propio WDI)
BIS_URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/M.{iso2}?format=csv"
BIS_MIN_MONTHS = 6                     # meses con dato para que cuente la media de un año
# zona del euro: año de entrada (desde entonces, la tasa del BCE; la nacional se interrumpe)
EURO_JOIN = {"AUT": 1999, "BEL": 1999, "DEU": 1999, "ESP": 1999, "FIN": 1999, "FRA": 1999,
             "IRL": 1999, "ITA": 1999, "LUX": 1999, "NLD": 1999, "PRT": 1999, "GRC": 2001,
             "SVN": 2007, "CYP": 2008, "MLT": 2008, "SVK": 2009, "EST": 2011, "LVA": 2014,
             "LTU": 2015, "HRV": 2023}

# Nombres en español y moneda (código ISO 4217, símbolo) de los países más probables.
# Para los demás, el asistente propone el nombre en inglés del Banco Mundial y pide la moneda.
COUNTRIES_ES = {
    "ARG": ("Argentina", "ARS", "$"), "BOL": ("Bolivia", "BOB", "Bs"),
    "BRA": ("Brasil", "BRL", "R$"), "CHL": ("Chile", "CLP", "$"),
    "COL": ("Colombia", "COP", "$"), "CRI": ("Costa Rica", "CRC", "₡"),
    "CUB": ("Cuba", "CUP", "$"), "DOM": ("República Dominicana", "DOP", "RD$"),
    "ECU": ("Ecuador", "USD", "US$"), "SLV": ("El Salvador", "USD", "US$"),
    "ESP": ("España", "EUR", "€"), "GTM": ("Guatemala", "GTQ", "Q"),
    "HND": ("Honduras", "HNL", "L"), "MEX": ("México", "MXN", "$"),
    "NIC": ("Nicaragua", "NIO", "C$"), "PAN": ("Panamá", "PAB", "B/."),
    "PRY": ("Paraguay", "PYG", "₲"), "PER": ("Perú", "PEN", "S/"),
    "URY": ("Uruguay", "UYU", "$"), "VEN": ("Venezuela", "VES", "Bs."),
    "USA": ("Estados Unidos", "USD", "US$"), "FRA": ("Francia", "EUR", "€"),
    "DEU": ("Alemania", "EUR", "€"), "ITA": ("Italia", "EUR", "€"),
    "PRT": ("Portugal", "EUR", "€"), "GBR": ("Reino Unido", "GBP", "£"),
    "CAN": ("Canadá", "CAD", "$"), "CHN": ("China", "CNY", "¥"), "JPN": ("Japón", "JPY", "¥"),
}


class FetchError(RuntimeError):
    """Error de descarga explicable al usuario (código desconocido, sin conexión, sin PIB…)."""


# --------------------------------------------------------------------------- descarga

def _get_one(job):
    source, name, url = job
    try:
        return source, name, url, fb._get(url, retries=3, timeout=60)
    except RuntimeError as exc:
        return source, name, url, exc


def ensure_pwt() -> tuple[Path, str]:
    """PWT 11.0 en la caché compartida: se descarga una sola vez para todos los países y se
    extrae a un JSON compacto (leer el xlsx cuesta ≈ 20 s; el extracto, milisegundos)."""
    if PWT_COMPACT.is_file() and PWT_META.is_file():
        return PWT_COMPACT, json.loads(PWT_META.read_text(encoding="utf-8"))["sha256"]
    PWT_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not PWT_CACHE.is_file():
        data = fb._get(fb.PWT_URL, retries=3, timeout=180)
        tmp = PWT_CACHE.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(PWT_CACHE)
    data = PWT_CACHE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    import openpyxl
    wb = openpyxl.load_workbook(PWT_CACHE, read_only=True, data_only=True)
    it = wb["Data"].iter_rows(values_only=True)
    ix = {h: k for k, h in enumerate(next(it))}
    out = {}
    for r in it:
        if not r or r[ix["countrycode"]] is None or r[ix["year"]] is None:
            continue                                    # filas vacías al final de la hoja
        out.setdefault(str(r[ix["countrycode"]]), {})[str(int(r[ix["year"]]))] = \
            {k: r[ix[k]] for k in PWT_VARS}
    wb.close()
    tmp = PWT_COMPACT.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    tmp.replace(PWT_COMPACT)
    PWT_META.write_text(json.dumps({"url": fb.PWT_URL, "sha256": sha, "bytes": len(data),
                                    "date": dt.date.today().isoformat()}) + "\n", encoding="utf-8")
    PWT_CACHE.unlink()                       # solo se conserva el extracto (1,8 MB frente a 5,6)
    return PWT_COMPACT, sha


def euro_suggestions(iso3: str, spans: dict[str, tuple[float, float]]):
    """D-33 (b): para un país de la zona del euro, régimen fijo sugerido y ruptura en el año de
    entrada para cada frecuencia cuyos datos la cruzan. spans: frecuencia → (t0, t1) en años
    decimales. Devuelve (regime, breaks, sugerencias) o None si no es del euro."""
    y = EURO_JOIN.get(iso3)
    if y is None:
        return None
    regime = {"current": "fixed", "since": f"{y}-01-01",
              "note": f"Miembro de la zona del euro desde {y}: la política monetaria la fija el "
                      "BCE para toda la zona (D-33)"}
    breaks = {f: [str(y) if f == "anual" else f"{y}Q1"]
              for f, (t0, t1) in spans.items() if t0 < y <= t1}
    sug = {"regime": (f"Zona del euro desde {y}: el BCE fija la tasa para toda la zona, así que "
                      "la regla de Taylor nacional no se aplica; se sugiere el modo fijo (tasa "
                      "exógena, ajuste por inflación; D-33). Puedes elegir «flexible»"),
           **{f"breaks_{f}": f"Entrada en el euro ({y}): cambio de régimen monetario (D-33)"
              for f in breaks}}
    return regime, breaks, sug


def fetch_bis(iso2: str, retries: int = 3, timeout: int = 60) -> bytes | None:
    """Serie mensual de la tasa de política del BIS (D-32). None si el BIS no tiene el país
    (404); RuntimeError si no se pudo conectar (se anota en el manifest y la descarga sigue)."""
    if not re.fullmatch(r"[A-Z0-9]{2}", iso2):
        return None
    last = None
    for k in range(retries):
        try:
            req = urllib.request.Request(BIS_URL.format(iso2=iso2), headers={"User-Agent": fb.UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            last = exc
        except OSError as exc:
            last = exc
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"No se pudo descargar la tasa de política del BIS ({iso2}): {last}")


def _bis_monthly(data: bytes) -> dict[int, list[float]]:
    """{año: [valores mensuales en %]} de un CSV del BIS (columnas TIME_PERIOD y OBS_VALUE)."""
    out: dict[int, list[float]] = {}
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        per, val = (r.get("TIME_PERIOD") or "").strip(), (r.get("OBS_VALUE") or "").strip()
        m = re.fullmatch(r"(\d{4})-(\d{2})", per)
        try:
            v = float(val)
        except ValueError:
            continue
        if m and math.isfinite(v):
            out.setdefault(int(m.group(1)), []).append(v)
    return out


def read_bis(raw: Path, iso3: str) -> dict[int, float]:
    """Tasa de política anual en % (media de los datos mensuales de fin de periodo; solo los
    años con al menos BIS_MIN_MONTHS meses). Zona del euro: la del BCE desde el año de entrada."""
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    bis = man.get("bis") or {}
    monthly: dict[int, list[float]] = {}
    own = bis.get("files", {}).get("own")
    if own:
        monthly = _bis_monthly((raw / own).read_bytes())
    euro = bis.get("files", {}).get("euro")
    if euro and iso3 in EURO_JOIN:
        for y, v in _bis_monthly((raw / euro).read_bytes()).items():
            if y >= EURO_JOIN[iso3]:
                monthly[y] = v
    return {y: sum(v) / len(v) for y, v in sorted(monthly.items()) if len(v) >= BIS_MIN_MONTHS}


def add_policy_rate(tab: dict, pol: dict[int, float]) -> None:
    """Añade la columna i_pol (fracción) tras i_pasiva; sin datos del BIS no se añade (D-32)."""
    if not pol:
        return
    k = tab["cols"].index("i_pasiva") + 1
    tab["cols"].insert(k, "i_pol")
    for row in tab["rows"]:                       # row[0] es el año; las columnas van detrás
        v = pol.get(row[0])
        row.insert(k + 1, None if v is None else v / 100)
    tab["policy_years"] = [y for y in pol if y in {r[0] for r in tab["rows"]}]


def _wdi_iso2(gdp: dict | list) -> str | None:
    try:
        return str(gdp[1][0]["country"]["id"]).upper()
    except (KeyError, IndexError, TypeError):
        return None


def download(iso3: str, date: str | None = None, force: bool = False) -> Path:
    """Descarga WDI y WEO de un país (en paralelo) y asegura la PWT en la caché."""
    registry.check_iso3(iso3)
    date = date or dt.date.today().isoformat()
    base = CACHE / "raw" / iso3 / date
    if (base / "manifest.json").is_file() and not force:
        return base                                    # ya descargado hoy: se reutiliza
    if base.exists():
        shutil.rmtree(base)
    jobs = ([("worldbank", f"{i}.json", WB_URL.format(iso3=iso3, ind=i)) for i in WB_INDICATORS]
            + [("imf", f"{i}.json", IMF_URL.format(iso3=iso3, ind=i)) for i in fb.IMF_INDICATORS])
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(_get_one, jobs))
    failed = [(n, r) for _, n, _, r in results if isinstance(r, Exception)]
    if any(n == f"{REQUIRED[0]}.json" for n, _ in failed):
        raise FetchError("No se pudo conectar con el Banco Mundial. Comprueba la conexión a "
                         "internet y vuelve a intentarlo.")
    gdp = next(r for s, n, _, r in results if n == f"{REQUIRED[0]}.json")
    try:
        d = json.loads(gdp)
    except ValueError:
        raise FetchError("El Banco Mundial devolvió una respuesta no válida") from None
    if isinstance(d, list) and d and isinstance(d[0], dict) and "message" in d[0]:
        raise FetchError(f"El Banco Mundial no reconoce el código {iso3}: comprueba que es un "
                         "código ISO 3166-1 alfa-3 (p. ej. PER, PRY, ARG)")
    if len(d) < 2 or not d[1] or not any(x.get("value") is not None for x in d[1]):
        raise FetchError(f"El Banco Mundial no tiene el PIB real de {iso3}")
    pwt_path, pwt_sha = ensure_pwt()
    manifest = {"date": date, "iso3": iso3, "files": [], "failed": [n for n, _ in failed],
                "pwt": {"path": str(pwt_path.relative_to(ROOT)), "sha256": pwt_sha}}
    # D-32: tasa de política del BIS (propia y, en la zona del euro, la del BCE)
    iso2 = _wdi_iso2(d)
    manifest["bis"] = {"iso2": iso2, "files": {}, "absent": []}
    for kind, code in (("own", iso2), ("euro", "XM" if iso3 in EURO_JOIN else None)):
        if not code:
            continue
        try:
            data = fetch_bis(code)
        except RuntimeError:
            manifest["failed"].append(f"bis/WS_CBPOL_M_{code}.csv")
            continue
        if data is None:
            manifest["bis"]["absent"].append(code)
            continue
        results.append(("bis", f"WS_CBPOL_M_{code}.csv", BIS_URL.format(iso2=code), data))
        manifest["bis"]["files"][kind] = f"bis/WS_CBPOL_M_{code}.csv"
    for source, name, url, data in results:
        if isinstance(data, Exception):
            continue
        p = base / source
        p.mkdir(parents=True, exist_ok=True)
        (p / name).write_bytes(data)
        manifest["files"].append({"source": source, "file": f"{source}/{name}", "url": url,
                                  "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (base / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return base


# --------------------------------------------------------------------------- construcción

def _safe_wb(raw: Path, ind: str) -> dict[int, float]:
    try:
        return fb.read_wb(raw, ind)
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _wb_country_name(raw: Path) -> str | None:
    try:
        d = json.loads((raw / "worldbank" / "NY.GDP.MKTP.KN.json").read_text(encoding="utf-8"))
        return d[1][0]["country"]["value"]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def base_year(raw: Path) -> int | None:
    """Año base del PIB en volumen: aquel en que coincide con el PIB a precios corrientes."""
    kn, cn = _safe_wb(raw, "NY.GDP.MKTP.KN"), _safe_wb(raw, "NY.GDP.MKTP.CN")
    best = [(abs(kn[y] / cn[y] - 1), y) for y in kn if y in cn and cn[y]]
    best = [b for b in best if b[0] < 0.005]
    return min(best)[1] if best else None


def suggested_start(pi: dict[int, float], first: int) -> tuple[int, str]:
    """Inicio sugerido: dos años después del último con inflación > 40 % (hiperinflación y
    estabilización distorsionan el Kalman con Phillips; criterio de D-24 para Bolivia)."""
    high = [y for y, v in pi.items() if v > 40]
    if high and max(high) + 2 > first:
        y = max(high) + 2
        return y, (f"{y} (excluye la inflación alta hasta {max(high)}, que distorsiona el "
                   "Kalman con Phillips)")
    return first, f"{first} (primer año con PIB)"


def build(raw: Path) -> tuple[dict, dict[str, str], dict]:
    """Borrador (country.json sugerido), CSV y extra (sugerencias, faltantes, origen)."""
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    iso3 = man["iso3"]
    pwt_path = ROOT / man["pwt"]["path"]
    wb_name = _wb_country_name(raw)
    name, code, symbol = COUNTRIES_ES.get(iso3, (wb_name or iso3, "", ""))
    t = fb.annual_table(raw, projections=False, iso3=iso3, pwt_path=pwt_path)
    tp = fb.annual_table(raw, projections=True, iso3=iso3, pwt_path=pwt_path)
    pol = read_bis(raw, iso3)                            # D-32
    for tab in (t, tp):
        add_policy_rate(tab, pol)
    years = t["years"]
    byear = base_year(raw)
    start, start_txt = suggested_start(t["pi"], years[0])
    alpha = round(t["alpha"], 3) if t["alpha"] is not None else None
    fx_last = max(t["fx"]) if t["fx"] else None
    weo_last = max(y for y in t["weo_pi"]) if t["weo_pi"] else None
    pi_star = round(t["weo_pi"][weo_last] / 100, 4) if weo_last else None
    bis_failed = any(f.startswith("bis/") for f in man["failed"])
    missing = [WB_INDICATORS[f.removesuffix(".json")] if f.removesuffix(".json") in WB_INDICATORS
               else f for f in man["failed"] if not f.startswith("bis/")]
    for ind, label in WB_INDICATORS.items():
        if ind not in [f.removesuffix(".json") for f in man["failed"]] and not _safe_wb(raw, ind):
            missing.append(label)
    if bis_failed:
        missing.append("Tasa de política monetaria (BIS): no se pudo descargar (vuelve a "
                       "intentarlo más tarde; mientras, r̄ usará la tasa pasiva o la activa)")
    elif not pol:
        missing.append("Tasa de política monetaria (BIS): no disponible para este país")
    unit = f"millones de {symbol or 'moneda local'}" + (f" de {byear}" if byear else "")
    meta = {
        "schema_version": registry.SCHEMA_VERSION, "iso3": iso3, "name": name,
        "currency": {"code": code, "symbol": symbol, "units": unit},
        "S_nominal": round(t["fx"][fx_last], 4) if fx_last else 1.0,
        "regime": {"current": "flexible"},
        "breaks": {"anual": []},
        "start_suggested": str(start),
        "kalman_phillips": True,
        "default_dataset": "anual",
        "r_bar_source": "auto",                          # D-32
        "sources": "Banco Mundial WDI; FMI WEO (DataMapper)"
                   + ("; Penn World Table 11.0" if t["has_pwt"] else "")
                   + ("; BIS (tasas de política monetaria)" if pol else ""),
        "downloaded": man["date"], "created": dt.date.today().isoformat(), "origin": "download",
    }
    euro = euro_suggestions(iso3, {"anual": (float(years[0]), float(years[-1]))})   # D-33
    if euro:
        meta["regime"], meta["breaks"] = euro[0], {"anual": [], **euro[1]}
    if byear:
        meta["base_year"] = byear
    if alpha is not None:
        meta["alpha_suggested"] = alpha
    if pi_star is not None:
        meta["pi_star"] = pi_star
    files = {}
    for fname, tab, proj in (("anual.csv", t, False), ("anual_con_proyecciones.csv", tp, True)):
        if proj and not tab["proj"]:
            continue
        hdr = _header(raw, name, proj, tab, byear, start_txt, alpha, t["has_pwt"], t["has_K"], symbol,
                      iso3=iso3)
        files[fname] = fb._write_csv(None, hdr, tab["cols"], tab["rows"])
    extra = {
        "wb_name": wb_name, "missing": missing, "pwt": t["has_pwt"], "capital": t["has_K"],
        "policy_rate": ([min(t["policy_years"]), max(t["policy_years"])]
                        if t.get("policy_years") else None),
        "suggestions": {
            "name": "Nombre en español" if iso3 in COUNTRIES_ES else "Nombre del Banco Mundial (inglés)",
            "S_nominal": f"Tipo de cambio oficial medio de {fx_last} (WDI, PA.NUS.FCRF)" if fx_last
                         else "Sin dato del WDI: escríbelo",
            "base_year": "Año en que el PIB en volumen coincide con el PIB corriente (WDI)"
                         if byear else "No se pudo detectar",
            "alpha_suggested": "1 − participación media del trabajo, PWT 11.0, 1990–2023"
                               if alpha is not None else "El país no está en la PWT: se usará 0,3",
            "start_suggested": start_txt,
            "pi_star": f"Inflación del WEO para {weo_last} (ancla de medio plazo)" if weo_last
                       else "Sin dato del WEO: escríbelo",
            "regime": "Compruébalo: el WDI no informa del régimen cambiario",
            "kalman_phillips": "Por defecto, sí (paper); desactívalo si la inflación no responde "
                               "al gap (p. ej. inflación cambiaria, D-24)",
            **(euro[2] if euro else {}),
            "r_bar_source": ("Automática: la tasa de política del BIS "
                             + (f"({t['policy_years'][0]}–{t['policy_years'][-1]})"
                                if t.get("policy_years") else "no está disponible: pasiva o activa")
                             + "; compara las opciones en la verificación (D-32)"),
        },
    }
    return meta, sync_files(meta, files), extra


def _header(raw, name, projections, t, byear, start_txt, alpha, has_pwt, has_K,
            symbol="", iso3="") -> list[str]:
    man = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    base = f"año base {byear}" if byear else "año base del WDI"
    has_pol = "i_pol" in t["cols"]
    pol_note = (f"; desde {EURO_JOIN[iso3]}, la del BCE" if has_pol and iso3 in EURO_JOIN
                and (man.get("bis") or {}).get("files", {}).get("euro") else "")
    h = [
        f"# titulo: {name} — datos anuales para el PIB potencial"
        + (" (con proyecciones del FMI)" if projections else ""),
        "# fuente: Banco Mundial WDI (API v2, actualizado " + fb.wb_updated(raw) + "); FMI WEO "
        "(DataMapper)" + ("; Penn World Table 11.0 (Feenstra, Inklaar y Timmer; "
                          "doi:10.34894/FABVLR)" if has_pwt else "")
        + ("; BIS, Central bank policy rates (WS_CBPOL)" if has_pol else ""),
        f"# fecha_descarga: {man['date']}",
        "# frecuencia: anual",
        "# sintetico: no",
        f"# unidades: Y, I, K, C, G, Itot, X, IM en millones de {symbol or 'moneda local'} constantes ({base}; "
        "volumen; la suma de componentes no cuadra exactamente por el encadenamiento); L en miles "
        "de ocupados (población activa × (1 − desempleo)); pi, i, i_pasiva"
        + (", i_pol" if has_pol else "") + ", u y ratios en "
        f"fracción; S en {symbol or 'moneda local'} por USD; ln_tt = ln(TT) − media; q = −(ln REER − media "
        "1990–2025): sube = depreciación real (D-04)",
        "# notas: descarga automática por código ISO3 (D-31). i = tasa ACTIVA del sistema "
        "financiero (D-25), i_pasiva = tasa de depósitos; "
        + (f"i_pol = tasa de política monetaria (BIS, media anual de los datos mensuales de fin "
           f"de periodo{pol_note}; D-32); " if has_pol else "")
        + "pi_e no se observa (el Kalman usa la "
        "inflación del año anterior); "
        + ("K = inventario permanente con la FBKF del WDI y la δ de PWT (D-24)" if has_K
           else "sin serie de FBKF suficiente: no hay K (la función de producción no se aplica)"),
        f"# inicio_sugerido: {start_txt}",
    ]
    if alpha is not None:
        h.append(f"# alpha_sugerido: {alpha:.3f} (1 − participación media del trabajo en PWT "
                 "11.0, 1990–2023)")
    if projections:
        h.append(f"# proyecciones: {t['proj'][0]}–{t['proj'][-1]} — Y crece al ritmo del WEO y "
                 "pi es la inflación del WEO; Y_proyeccion = 1 en esos años. Sirven para reducir "
                 "el sesgo de final de muestra del HP; NO son datos observados.")
    return h


def purge_raw(iso3: str) -> int:
    """Borra las descargas de un país de la caché (al borrar el país, D-31). Devuelve bytes."""
    d = CACHE / "raw" / registry.check_iso3(iso3)
    if not d.is_dir() or d.is_symlink():
        return 0
    freed = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
    shutil.rmtree(d)
    return freed


def import_country(iso3: str, date: str | None = None, force: bool = False) -> dict:
    """Descarga, construye, valida y deja el borrador en el área provisional."""
    raw = download(iso3, date, force)
    meta, files, extra = build(raw)
    report = validate_package(meta, files)
    token = registry.create_staging(meta, files, {**extra, "validation": report})
    return {"token": token, "meta": meta, "extra": extra, "validation": report,
            "exists": registry.exists(iso3),
            "files": {n: len(t.encode("utf-8")) for n, t in files.items()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.tools.fetch_country")
    ap.add_argument("iso3")
    ap.add_argument("--date")
    ap.add_argument("--force", action="store_true", help="vuelve a descargar aunque exista")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--save", action="store_true", help="guarda con los valores sugeridos")
    a = ap.parse_args(argv)
    try:
        r = import_country(a.iso3.upper(), a.date, a.force)
    except (FetchError, registry.CountryError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    m, v = r["meta"], r["validation"]
    print(f"{m['name']} ({m['iso3']}): {', '.join(f'{n} {b // 1024} KB' for n, b in r['files'].items())}")
    print(f"  sugerencias: S = {m['S_nominal']}, año base = {m.get('base_year')}, "
          f"α = {m.get('alpha_suggested')}, inicio = {m['start_suggested']}, π* = {m.get('pi_star')}")
    if r["extra"]["missing"]:
        print("  sin datos: " + "; ".join(r["extra"]["missing"]))
    print(f"  validación: {v['counts']} → {'se puede guardar' if v['ok'] else 'NO se puede guardar'}")
    if a.report:
        for i in v["items"]:
            print(f"   [{i['level']}] {i.get('file', '')} {i.get('column', '')} {i['message']}"
                  + (f" {i['periods']}" if i.get("periods") else ""))
    if a.save:
        if not v["ok"]:
            registry.discard_staging(r["token"])
            print("  no se guarda: hay errores", file=sys.stderr)
            return 1
        path = registry.commit_staging(r["token"], replace=True)
        print(f"  guardado en {path.relative_to(ROOT)}")
    else:
        print(f"  borrador: {r['token']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
