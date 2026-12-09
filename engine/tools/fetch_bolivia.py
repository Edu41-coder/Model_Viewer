"""Datos de Bolivia para la sección 5 (PIB potencial): descarga y construcción reproducibles.

    .venv/bin/python -m engine.tools.fetch_bolivia download     descarga las fuentes en
                                                                storage/cache/raw/BOL/<fecha>/
    .venv/bin/python -m engine.tools.fetch_bolivia build        construye el paquete de país BOL
                                                                a partir de la descarga más reciente
    .venv/bin/python -m engine.tools.fetch_bolivia build --check   comprueba sin escribir

Desde la etapa 13 (D-31) Bolivia es un paquete de país (storage/countries/BOL/, engine/countries)
que el usuario puede borrar. ``build`` lo vuelve a crear: usa la descarga más reciente de
storage/cache/raw/BOL/ o, si no hay ninguna, la copia congelada de tests/fixtures/bolivia_raw/
(así Bolivia se puede restaurar sin conexión).

Fuentes (URL fijas, sin datos del usuario en las peticiones):
  - Banco Mundial, WDI (API v2): PIB real, FBKF, inflación, tasas, tipo de cambio, empleo,
    ratios de demanda.
  - FMI, World Economic Outlook (API DataMapper): crecimiento e inflación, con proyecciones.
  - Penn World Table 11.0 (Dataverse, doi:10.34894/FABVLR): capital, empleo, participación
    del trabajo, depreciación.
  - INE Bolivia, PIB trimestral, año de referencia 2017 (cuadro 03.03, volumen encadenado).
  - INE Bolivia, PIB trimestral a precios constantes de 1990 (cuadro 01.01.01), descargado a mano
    por el usuario (no tiene URL fija): ``download`` lo copia de storage/fuentes/BOL/ (D-36).

Salidas (paquete BOL):
  anual.csv                       observado (1960–2025)
  anual_con_proyecciones.csv      ídem + 2026–2031 con el crecimiento del WEO
  trimestral.csv                  INE base 2017, retropolado a 1990 con la base 1990 (D-36),
                                  desestacionalizado (STL) y original
  country.json                    metadatos y valores del modelo (BOLIVIA_META)

Los ficheros descargados son datos no confiables: JSON se lee con json; xlsx con openpyxl
(solo valores). Decisiones de construcción en docs/decisions.md D-24.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from engine.countries import registry
from engine.countries.merge import reapply_imports, strip_imports

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "storage" / "cache" / "raw" / "BOL"            # descargas nuevas
RAW_FROZEN = ROOT / "tests" / "fixtures" / "bolivia_raw"    # copia congelada (D-31)
ISO3 = "BOL"

# country.json de Bolivia (D-31). Valores del modelo: D-14, D-24 y D-25.
BOLIVIA_META = {
    "schema_version": 1, "iso3": ISO3, "name": "Bolivia",
    "currency": {"code": "BOB", "symbol": "Bs", "units": "millones de Bs de 2017"},
    "base_year": 2017,
    "S_nominal": 12.5,
    "regime": {"current": "flexible", "since": "2026-06-29",
               "note": "tipo de cambio fijo a 6,96 Bs/USD desde nov. 2011; régimen flexible desde "
                       "el 29-jun-2026 (Resolución Ministerial 245/2026 y R. de Directorio del BCB "
                       "88/2026); fluctúa entre 12 y 13 Bs/USD (dic. 2026)"},
    "breaks": {"anual": ["2012", "2026"], "trimestral": ["2011Q4", "2026Q3"]},
    "pi_star": 0.05,
    "start_suggested": "1990",
    "alpha_suggested": 0.489,
    "kalman_phillips": False,
    "default_dataset": "anual",
    "sources": "Banco Mundial WDI; FMI WEO oct-2026; Penn World Table 11.0; INE Bolivia "
               "(PIB trimestral, año de referencia 2017)",
    "origin": "download",
}
UA = "model-viewer-data-fetch/1.0"

WB_URL = "https://api.worldbank.org/v2/country/BOL/indicator/{}?format=json&per_page=200&date=1960:2026"
WB_INDICATORS = {
    "NY.GDP.MKTP.KN": "PIB, moneda local constante (año de referencia 2017)",
    "NE.GDI.FTOT.KN": "Formación bruta de capital fijo, moneda local constante",
    "FP.CPI.TOTL.ZG": "Inflación, IPC (% anual)",
    "FR.INR.DPST": "Tasa de interés pasiva (%)",
    "FR.INR.LEND": "Tasa de interés activa (%)",
    "PA.NUS.FCRF": "Tipo de cambio oficial (Bs/USD, promedio)",
    "SL.TLF.TOTL.IN": "Población activa",
    "SL.UEM.TOTL.ZS": "Desempleo (% de la población activa, estimación OIT)",
    "TT.PRI.MRCH.XD.WD": "Términos de intercambio netos (2015 = 100)",
    "NE.CON.PRVT.ZS": "Consumo privado (% del PIB)",
    "NE.CON.GOVT.ZS": "Consumo del gobierno (% del PIB)",
    "NE.GDI.TOTL.ZS": "Formación bruta de capital (% del PIB)",
    "NE.EXP.GNFS.ZS": "Exportaciones (% del PIB)",
    "NE.IMP.GNFS.ZS": "Importaciones (% del PIB)",
    "NE.CON.PRVT.KN": "Consumo privado, moneda local constante",
    "NE.CON.GOVT.KN": "Consumo del gobierno, moneda local constante",
    "NE.GDI.TOTL.KN": "Formación bruta de capital, moneda local constante",
    "NE.EXP.GNFS.KN": "Exportaciones, moneda local constante",
    "NE.IMP.GNFS.KN": "Importaciones, moneda local constante",
    "PX.REX.REER": "Tipo de cambio real efectivo (2010 = 100; sube = apreciación)",
}
IMF_URL = "https://www.imf.org/external/datamapper/api/v1/{}/BOL"
IMF_INDICATORS = {"NGDP_RPCH": "Crecimiento del PIB real (%)",
                  "PCPIPCH": "Inflación media, IPC (%)",
                  "LUR": "Desempleo (%)"}
PWT_URL = "https://dataverse.nl/api/access/datafile/554105"          # pwt110.xlsx
INE_URL = "https://www.ine.gob.bo/referencia2017/CUADROS/pagina_web/G_03.03.xlsx"
# D-36: PIB trimestral base 1990 (cuadro 01.01.01), fuente manual: el usuario lo deja en
# storage/fuentes/BOL/ y `download` lo copia a la descarga con su sha256
FUENTES = ROOT / "storage" / "fuentes" / ISO3
INE1990_FILE = "ine/G_01.01.01_base1990.xlsx"
INE1990_LABEL = ("INE Bolivia, cuadro 01.01.01 'Producto interno bruto a precios constantes por "
                 "actividad económica según trimestre' (miles de Bs de 1990)")

BREAKS_ANNUAL = "2012, 2026"
BREAKS_QUARTERLY = "2011Q4, 2026Q3"
REGIME_NOTE = ("tipo de cambio fijo a 6,96 Bs/USD desde nov. 2011; régimen flexible desde el "
               "29-jun-2026 (Resolución Ministerial 245/2026 y R. de Directorio del BCB 88/2026)")


# --------------------------------------------------------------------------- descarga

def _get(url: str, retries: int = 3, timeout: int = 120) -> bytes:
    last = None
    for k in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except OSError as exc:                     # incluye URLError y tiempos agotados
            last = exc
            time.sleep(2 * (k + 1))
    raise RuntimeError(f"No se pudo descargar {url}: {last}")


def download(date: str | None = None) -> Path:
    date = date or dt.date.today().isoformat()
    base = RAW / date
    if base.exists():
        raise FileExistsError(f"Ya existe {base.relative_to(ROOT)}: bórrala o usa otra fecha")
    jobs = ([("worldbank", f"{i}.json", WB_URL.format(i)) for i in WB_INDICATORS]
            + [("imf", f"{i}.json", IMF_URL.format(i)) for i in IMF_INDICATORS]
            + [("pwt", "pwt110.xlsx", PWT_URL), ("ine", "G_03.03.xlsx", INE_URL)])
    manifest = {"date": date, "files": []}
    for source, name, url in jobs:
        d = base / source                          # una carpeta nueva por fuente
        d.mkdir(parents=True, exist_ok=True)
        data = _get(url)
        (d / name).write_bytes(data)
        manifest["files"].append({"source": source, "file": f"{source}/{name}", "url": url,
                                  "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        print(f"  {source}/{name}: {len(data)} bytes")
    src = find_ine1990(FUENTES)
    if src is None:
        print("  aviso: no hay cuadro 01.01.01 (base 1990) en storage/fuentes/BOL/: la serie "
              "trimestral empezará en 2017 (D-36)")
    else:
        data = src.read_bytes()
        (base / "ine").mkdir(parents=True, exist_ok=True)
        (base / INE1990_FILE).write_bytes(data)
        manifest["files"].append({"source": "ine", "file": INE1990_FILE,
                                  "url": f"manual: storage/fuentes/{ISO3}/{src.name}",
                                  "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        print(f"  {INE1990_FILE}: {len(data)} bytes (copiado de {src.name})")
    (base / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return base


def find_ine1990(folder: Path) -> Path | None:
    """El cuadro 01.01.01 del INE (PIB a precios constantes de 1990) entre los ficheros del
    usuario: se reconoce por el título, no por el nombre del fichero."""
    from engine.countries.tabular import TableError, read_table
    for f in sorted(folder.glob("*.xls*")) if folder.is_dir() else []:
        try:
            t = read_table(f.read_bytes(), f.name)
        except (TableError, OSError):
            continue
        title = " ".join(t.title).upper()
        if "PRECIOS CONSTANTES" in title and "TRIMESTRE" in title and "VARIACI" not in title \
                and any(_is_gdp(c) for c in t.columns):
            return f
    return None


def _is_gdp(name: str) -> bool:
    from engine.countries.mapping import norm
    return norm(name).startswith("pib a precios de mercado")


def latest_raw(base: Path | None = None) -> Path:
    """Descarga más reciente de ``base``; por defecto, de RAW y, si está vacía, de RAW_FROZEN."""
    for d in ([base] if base else [RAW, RAW_FROZEN]):
        dirs = sorted(x for x in d.glob("????-??-??") if (x / "manifest.json").is_file())
        if dirs:
            return dirs[-1]
    raise FileNotFoundError("No hay descargas: ejecuta primero 'download'")


# --------------------------------------------------------------------------- lectura

def read_wb(raw: Path, ind: str) -> dict[int, float]:
    d = json.loads((raw / "worldbank" / f"{ind}.json").read_text(encoding="utf-8"))
    if len(d) < 2 or not d[1]:
        return {}
    return {int(x["date"]): float(x["value"]) for x in d[1] if x.get("value") is not None}


def wb_updated(raw: Path) -> str:
    d = json.loads((raw / "worldbank" / "NY.GDP.MKTP.KN.json").read_text(encoding="utf-8"))
    return str(d[0].get("lastupdated", "?"))


def read_imf(raw: Path, ind: str, iso3: str = ISO3) -> dict[int, float]:
    d = json.loads((raw / "imf" / f"{ind}.json").read_text(encoding="utf-8"))
    vals = d.get("values", {}).get(ind, {}).get(iso3, {})
    return {int(k): float(v) for k, v in vals.items() if v is not None}


def read_pwt(raw: Path, iso3: str = ISO3, path: Path | None = None) -> dict[int, dict]:
    """Filas de un país de la PWT 11.0. ``path``: el xlsx, o el extracto JSON de la caché
    compartida (D-31: {ISO3: {año: {variable: valor}}}, que se lee en milisegundos)."""
    if path is not None and path.suffix == ".json":
        d = json.loads(path.read_text(encoding="utf-8")).get(iso3, {})
        return {int(y): v for y, v in d.items()}
    import openpyxl
    wb = openpyxl.load_workbook(path or raw / "pwt" / "pwt110.xlsx", read_only=True, data_only=True)
    it = wb["Data"].iter_rows(values_only=True)
    hdr = next(it)
    ix = {h: k for k, h in enumerate(hdr)}
    out = {}
    for r in it:
        if r[ix["countrycode"]] == iso3:
            out[int(r[ix["year"]])] = {k: r[ix[k]] for k in ("rnna", "emp", "labsh", "delta",
                                                            "rtfpna", "rgdpna")}
    wb.close()
    return out


def read_ine_quarterly(raw: Path) -> tuple[list[str], list[float]]:
    """Cuadro 03.03: fila 'PERIODO' con años, fila siguiente con I..IV, fila del PIB."""
    import openpyxl
    ws = openpyxl.load_workbook(raw / "ine" / "G_03.03.xlsx", read_only=True,
                                data_only=True).worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    h = next(k for k, r in enumerate(rows) if any(str(v).strip() == "PERIODO" for v in r if v))
    years_row, q_row = rows[h], rows[h + 1]
    gdp = next(r for r in rows[h + 2:] if r[1] and str(r[1]).upper().startswith("PRODUCTO"))
    roman = {"I": 1, "II": 2, "III": 3, "IV": 4}
    periods, values, year = [], [], None
    for j in range(2, len(q_row)):
        if years_row[j] is not None:
            year = int(str(years_row[j]).split()[0])
        q = str(q_row[j] or "").strip()
        if q in roman and gdp[j] not in (None, "", " "):
            periods.append(f"{year}Q{roman[q]}")
            values.append(float(gdp[j]))
    return periods, values


def read_ine1990(raw: Path) -> tuple[list[str], list[float]] | None:
    """Cuadro 01.01.01 (base 1990, formato anidado: año y sus trimestres) → PIB a precios de
    mercado por trimestre. None si la descarga no lo trae (D-36)."""
    f = raw / INE1990_FILE
    if not f.is_file():
        return None
    from engine.countries.periods import interpret
    from engine.countries.tabular import read_table
    t = read_table(f.read_bytes(), f.name)
    pr = interpret(t.labels)
    if pr.frequency != "trimestral":
        raise ValueError(f"{INE1990_FILE}: se esperaba una serie trimestral")
    j = next(k for k, c in enumerate(t.columns) if _is_gdp(c))
    out = [(p, v) for p, v in zip(pr.periods, t.values[j]) if p and v is not None]
    return [p for p, _ in out], [float(v) for _, v in out]


def retropolate(periods: list[str], values: list[float], old: tuple[list[str], list[float]]
                ) -> tuple[list[str], list[float], dict | None]:
    """D-36: alarga la serie base 2017 hacia atrás con la base 1990, reescalada con el cociente
    del primer año común (como el WDI y el INE: el empalme en la unión conserva las tasas de
    variación de la base 1990 hasta 2017)."""
    if old is None:
        return periods, values, None
    op, ov = old
    first_year = periods[0][:4]
    q = [p for p in periods if p.startswith(first_year)]
    if len(q) != 4 or not all(p in op for p in q):
        raise ValueError(f"La base 1990 no cubre el año {first_year} completo: no se puede empalmar")
    new = dict(zip(periods, values))
    factor = sum(new[p] for p in q) / sum(ov[op.index(p)] for p in q)
    back = [(p, v * factor) for p, v in zip(op, ov) if p < periods[0]]
    info = {"factor": factor, "first": back[0][0], "last": back[-1][0], "year": first_year} \
        if back else None
    return [p for p, _ in back] + periods, [v for _, v in back] + values, info


# --------------------------------------------------------------------------- construcción

def perpetual_inventory(inv: dict[int, float], delta: dict[int, float], years: list[int]) -> dict:
    """K al inicio de cada año: K_{t+1} = (1−δ_t)K_t + I_t; K_0 = I_0/(g_I + δ_0) (Harberger,
    g_I = crecimiento medio de la inversión en los 10 primeros años)."""
    y0 = years[0]
    g = (inv[y0 + 10] / inv[y0]) ** 0.1 - 1.0
    K = {y0: inv[y0] / (max(g, 0.0) + delta[y0])}
    for y in years:                                # el último K es el del año siguiente
        K[y + 1] = (1 - delta[y]) * K[y] + inv[y]
    return K


def _fmt(v) -> str:
    return "" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:.10g}"


def _write_csv(path: Path, header: list[str], columns: list[str], rows: list[list]) -> str:
    lines = header + ["periodo," + ",".join(columns)]
    for r in rows:
        lines.append(",".join([str(r[0])] + [_fmt(v) for v in r[1:]]))
    text = "\n".join(lines) + "\n"
    return text


def build_annual(raw: Path, projections: bool) -> str:
    t = annual_table(raw, projections)
    return _write_csv(None, annual_header(raw, projections, t), t["cols"], t["rows"])


def annual_table(raw: Path, projections: bool, iso3: str = ISO3,
                 pwt_path: Path | None = None) -> dict:
    """Filas de la serie anual a partir de una descarga (WDI, WEO, PWT). La usan Bolivia y
    engine/tools/fetch_country.py (D-31); con Bolivia, todas las series existen. Para otros
    países, lo que falta queda vacío: sin FBKF suficiente no hay K; sin δ de la PWT se usa
    δ = 0,05 (supuesto del paper); sin REER no hay q; sin PWT no hay α sugerido."""
    gdp = read_wb(raw, "NY.GDP.MKTP.KN")
    gfcf = read_wb(raw, "NE.GDI.FTOT.KN")
    cpi = read_wb(raw, "FP.CPI.TOTL.ZG")
    dep, lend = read_wb(raw, "FR.INR.DPST"), read_wb(raw, "FR.INR.LEND")
    fx = read_wb(raw, "PA.NUS.FCRF")
    lf, unemp = read_wb(raw, "SL.TLF.TOTL.IN"), read_wb(raw, "SL.UEM.TOTL.ZS")
    tt = read_wb(raw, "TT.PRI.MRCH.XD.WD")
    ratios = {k: read_wb(raw, i) for k, i in (("c_ratio", "NE.CON.PRVT.ZS"),
                                               ("g_ratio", "NE.CON.GOVT.ZS"),
                                               ("inv_ratio", "NE.GDI.TOTL.ZS"),
                                               ("x_ratio", "NE.EXP.GNFS.ZS"),
                                               ("im_ratio", "NE.IMP.GNFS.ZS"))}
    real = {k: read_wb(raw, i) for k, i in (("C", "NE.CON.PRVT.KN"), ("G", "NE.CON.GOVT.KN"),
                                            ("Itot", "NE.GDI.TOTL.KN"), ("X", "NE.EXP.GNFS.KN"),
                                            ("IM", "NE.IMP.GNFS.KN"))}
    reer = read_wb(raw, "PX.REX.REER")
    # q del modelo: sube = depreciación real (D-04); el REER del WDI sube con la apreciación
    reer_sel = [math.log(v) for y, v in reer.items() if 1990 <= y <= 2025]
    reer_mean = float(np.mean(reer_sel)) if reer_sel else 0.0
    weo_g, weo_pi = read_imf(raw, "NGDP_RPCH", iso3), read_imf(raw, "PCPIPCH", iso3)
    pwt = read_pwt(raw, iso3, pwt_path)

    years = sorted(gdp)
    last_obs = years[-1]
    # capital por inventario permanente con la FBKF del WDI y la δ de PWT (D-24)
    inv_years = sorted(gfcf)
    pwt_delta = {y: pwt[y]["delta"] for y in pwt if pwt[y]["delta"] is not None}
    last_d = pwt_delta[max(pwt_delta)] if pwt_delta else 0.05
    K = {}
    if len(inv_years) >= 11 and inv_years[-1] - inv_years[0] == len(inv_years) - 1:
        delta = {y: pwt_delta.get(y, last_d) for y in range(inv_years[0], inv_years[-1] + 1)}
        K = perpetual_inventory(gfcf, delta, inv_years)
    tt_mean = float(np.mean([math.log(v) for v in tt.values()])) if tt else 0.0

    all_years = list(years)
    proj = []
    if projections:
        y = last_obs
        level = gdp[last_obs]
        while y + 1 in weo_g and y + 1 <= 2031:
            y += 1
            level *= 1 + weo_g[y] / 100
            gdp = {**gdp, y: level}
            proj.append(y)
        all_years += proj

    cols = ["Y", "Y_proyeccion", "pi", "i", "i_pasiva", "ln_tt", "S", "I", "K", "L", "u",
            "K_pwt", "L_pwt", "labsh_pwt", "delta_pwt", "c_ratio", "g_ratio", "inv_ratio",
            "x_ratio", "im_ratio", "C", "G", "Itot", "X", "IM", "q"]
    rows = []
    for y in all_years:
        p = pwt.get(y, {})
        L = lf[y] * (1 - unemp[y] / 100) / 1e3 if y in lf and y in unemp else None
        pi = cpi.get(y, None)
        if pi is None and y in proj:
            pi = weo_pi.get(y)
        rows.append([
            y, gdp[y] / 1e6, 1.0 if y in proj else 0.0,
            None if pi is None else pi / 100,
            lend[y] / 100 if y in lend else None, dep[y] / 100 if y in dep else None,
            math.log(tt[y]) - tt_mean if y in tt else None,
            fx.get(y), gfcf[y] / 1e6 if y in gfcf else None,
            K[y] / 1e6 if y in K else None, L,
            unemp[y] / 100 if y in unemp else None,
            p.get("rnna"), p["emp"] * 1e3 if p.get("emp") is not None else None,
            p.get("labsh"), p.get("delta"),
            *[ratios[k][y] / 100 if y in ratios[k] else None for k in
              ("c_ratio", "g_ratio", "inv_ratio", "x_ratio", "im_ratio")],
            *[real[k][y] / 1e6 if y in real[k] else None for k in ("C", "G", "Itot", "X", "IM")],
            reer_mean - math.log(reer[y]) if y in reer else None,
        ])
    labsh = [pwt[y]["labsh"] for y in pwt if y >= 1990 and pwt[y]["labsh"] is not None]
    alpha = 1 - float(np.mean(labsh)) if labsh else None
    return {"cols": cols, "rows": rows, "proj": proj, "alpha": alpha, "years": all_years,
            "pi": cpi, "weo_pi": weo_pi, "fx": fx, "has_pwt": bool(pwt), "has_K": bool(K)}


def annual_header(raw: Path, projections: bool, t: dict) -> list[str]:
    proj, alpha = t["proj"], t["alpha"]
    manifest = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    header = [
        "# titulo: Bolivia — datos anuales para el PIB potencial"
        + (" (con proyecciones del FMI)" if projections else ""),
        "# fuente: Banco Mundial WDI (API v2, actualizado " + wb_updated(raw) + "); FMI WEO "
        "oct-2026 (DataMapper); Penn World Table 11.0 (Feenstra, Inklaar y Timmer; "
        "doi:10.34894/FABVLR)",
        f"# fecha_descarga: {manifest['date']}",
        "# frecuencia: anual",
        "# sintetico: no",
        f"# rupturas: {BREAKS_ANNUAL}",
        f"# regimen: {REGIME_NOTE}",
        "# unidades: Y, I, K en millones de Bs, año de referencia 2017 (volumen); L en miles "
        "de ocupados (población activa × (1 − desempleo)); pi, i, i_pasiva, u y ratios en "
        "fracción; S en Bs/USD (antes de 1987, en la unidad monetaria vigente convertida por el WDI); ln_tt = ln(TT) − media 2005–2024; K_pwt en millones de Bs de "
        "2021 (PWT rnna); L_pwt en miles (PWT emp); C, G, Itot (formación bruta de capital), X, IM "
        "en millones de Bs de 2017 (WDI, volumen; la suma no cuadra exactamente por el "
        "encadenamiento); q = −(ln REER − media 1990–2025): sube = depreciación real (D-04)",
        "# notas: i = tasa ACTIVA del sistema financiero (coste del crédito, la tasa que "
        "importa para la IS; el BCB no tiene una tasa de política tipo Taylor; D-25), i_pasiva "
        "= tasa de depósitos; pi_e no se observa (el Kalman usa la inflación del año "
        "anterior); K = inventario permanente con la FBKF del WDI y la δ anual de PWT (D-24)",
        "# kalman_phillips: no (la inflación reciente responde a presiones cambiarias, no al "
        "gap; ver D-24 y D-25)",
        "# inicio_sugerido: 1990 (excluye la hiperinflación de 1984–85 y la estabilización "
        "de 1985–86, que distorsionan el Kalman con Phillips)",
        f"# alpha_sugerido: {alpha:.3f} (1 − participación media del trabajo en PWT 11.0, "
        "1990–2023)",
    ]
    if projections:
        header.append(f"# proyecciones: {proj[0]}–{proj[-1]} — Y crece al ritmo del WEO de "
                      "oct-2026 y pi es la inflación del WEO; Y_proyeccion = 1 en esos años. "
                      "Sirven para reducir el sesgo de final de muestra del HP; NO son datos "
                      "observados.")
    return header


def build_quarterly(raw: Path) -> str:
    from statsmodels.tsa.seasonal import STL
    periods, y_nsa = read_ine_quarterly(raw)
    periods, y_nsa, splice = retropolate(periods, y_nsa, read_ine1990(raw))
    ly = np.log(np.array(y_nsa))
    res = STL(ly, period=4, robust=True).fit()
    y_sa = np.exp(ly - res.seasonal)
    manifest = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    source = ("# fuente: INE Bolivia, cuadro 03.03 'Medidas de volumen encadenadas del PIB por "
              "tipo de gasto según trimestre' (" + INE_URL + "); cifras 2022–2025 preliminares")
    if splice:
        source += f"; {splice['first']}–{splice['last']}: {INE1990_LABEL}, descarga manual"
    header = [
        "# titulo: Bolivia — PIB trimestral (INE, año de referencia 2017, volumen encadenado"
        + ("; retropolado a 1990 con la base 1990)" if splice else ")"),
        source,
        f"# fecha_descarga: {manifest['date']}",
        "# frecuencia: trimestral",
        "# sintetico: no",
        f"# rupturas: {BREAKS_QUARTERLY}",
        f"# regimen: {REGIME_NOTE}",
        "# unidades: Y y Y_nsa en millones de Bs, año de referencia 2017, por trimestre",
    ]
    if splice:
        header.append(f"# empalme: Y_nsa {splice['first']}..{splice['last']} = base 1990 × "
                      f"{splice['factor']:.10g} (cociente de {splice['year']} entre las dos "
                      "bases, como el WDI; D-36)")
    header.append(
        "# notas: Y está desestacionalizado con STL robusto sobre ln Y (periodo 4) porque el "
        "INE no publica la serie ajustada en este cuadro; Y_nsa es la serie original"
        + (f" (antes de {splice['year']}, la base 1990 reescalada). Las dos bases no crecen "
           "igual después de 2017 (2020: −8,7 % en base 1990 y −12,7 % en base 2017): desde "
           f"{splice['year']} manda la base 2017 (D-36)." if splice else
           ". La serie empieza en 2017: es corta para el Kalman y la función de producción "
           "(D-24)."))
    rows = [[p, a, b] for p, a, b in zip(periods, y_sa, y_nsa)]
    return _write_csv(None, header, ["Y", "Y_nsa"], rows)


OUTPUTS = {
    "anual.csv": lambda raw: build_annual(raw, projections=False),
    "anual_con_proyecciones.csv": lambda raw: build_annual(raw, projections=True),
    "trimestral.csv": build_quarterly,
}


def country_meta(raw: Path) -> dict:
    date = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))["date"]
    meta = {**BOLIVIA_META, "downloaded": date}
    if (raw / INE1990_FILE).is_file():           # D-36
        meta["sources"] += "; INE Bolivia (PIB trimestral base 1990, cuadro 01.01.01, para 1990–2016)"
    return meta


def build(check: bool = False, raw: Path | None = None) -> int:
    """Construye (o comprueba) el paquete BOL. Conserva calibration.json y rehace
    validation.json con las series nuevas."""
    raw = raw or latest_raw()
    files = {name: fn(raw) for name, fn in OUTPUTS.items()}
    meta = country_meta(raw)
    exists = registry.exists(ISO3)
    if check:
        bad = 0
        d = registry.country_dir(ISO3)
        want = {**files, "country.json": json.dumps(meta, ensure_ascii=False, indent=1) + "\n"}
        for name, text in want.items():
            cur = (d / name).read_text(encoding="utf-8") if exists and (d / name).is_file() else None
            # D-35: lo importado por el usuario no es parte de la descarga: se quita antes de comparar
            auto, entries = strip_imports(cur) if cur is not None and name.endswith(".csv") \
                else (cur, [])
            same = auto == text
            extra = ""
            if entries:
                extra = " (con datos importados: " + ", ".join(
                    f"{e.get('col')} {e.get('periodos')} [{e.get('modo')}]" for e in entries) + ")"
            print(f"  {name}: {'al día' if same else 'DESACTUALIZADO'}{extra}")
            bad += not same
        return 1 if bad else 0
    if exists:
        d = registry.country_dir(ISO3)
        if (d / "calibration.json").is_file():
            files["calibration.json"] = (d / "calibration.json").read_text(encoding="utf-8")
        # D-35: conserva lo importado por el usuario sobre las series regeneradas
        for name in list(files):
            if name.endswith(".csv") and (d / name).is_file():
                files[name] = reapply_imports(files[name], (d / name).read_text(encoding="utf-8"))
    # el informe de verificación se rehace con las series nuevas (antes se conservaba el viejo)
    from engine.countries.validate import validate_package
    preset = json.loads(files["calibration.json"]) if "calibration.json" in files else None
    rep = validate_package(meta, {k: v for k, v in files.items() if k.endswith(".csv")}, preset)
    files["validation.json"] = json.dumps(rep, ensure_ascii=False, indent=1) + "\n"
    path = registry.write_country(ISO3, meta, files, replace=True)
    for name, text in files.items():
        print(f"  escrito {path.name}/{name} ({text.count(chr(10))} líneas)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.tools.fetch_bolivia")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download")
    d.add_argument("--date", help="carpeta de destino (por defecto, hoy)")
    b = sub.add_parser("build")
    b.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "download":
        print(f"descargado en {download(a.date).relative_to(ROOT)}")
        return 0
    return build(a.check)


if __name__ == "__main__":
    sys.exit(main())
