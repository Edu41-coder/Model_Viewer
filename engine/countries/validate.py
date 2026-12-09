"""Verificación de un paquete de país antes de guardarlo (D-31, etapa 13.2).

    validate_package(meta, files, preset=None, run_model=True) -> informe (dict JSON)

Tres niveles:
  1. ESTRUCTURA (error: impide guardar): country.json con su esquema, CSV legibles (separador,
     cabecera, periodos consecutivos y sin duplicados, una sola frecuencia, números válidos),
     columna Y positiva y sin huecos interiores, metadatos mínimos (fuente, unidades), tamaños.
  2. PLAUSIBILIDAD (aviso): unidades (tasas en % en lugar de fracción), signos, rangos, saltos
     atípicos del PIB, huecos, identidad Y = C + I + G + X − IM y suma de ratios, coherencia
     anual–trimestral, longitud mínima por método, columnas que faltan para cada vía, coherencia
     entre country.json y las cabeceras de los CSV.
  3. COHERENCIA CON EL MODELO (aviso): la vía C se ejecuta (HP, tendencia log-lineal y función de
     producción; el Kalman no, por tiempo) y se revisan los gaps; si se da un preset (calibración
     de prueba, etapa 13.4) se pasan las restricciones del modelo (checks.py).

Coherente con la regla general del proyecto: las restricciones del modelo avisan sin bloquear;
solo los errores de estructura impiden guardar.

Los umbrales se fijaron con los datos reales de Bolivia (que pasan sin errores):
identidad de la demanda ≤ 3,3 % (volúmenes encadenados, no aditivos), ratios a ±0,02 %,
crecimiento anual entre −13,6 % y +9,6 %, suma de trimestres = año a ±0,2 %.
"""
from __future__ import annotations

import csv
import io
import math
import re

import numpy as np

from engine.potential.data import PERIODS_PER_YEAR, Dataset, parse_csv, parse_period

from . import registry

MAX_CSV_BYTES = 2 * 1024 * 1024          # límite del puente PHP → Python
MAX_ROWS = 5000
MAX_COLS = 60
PERIOD_HEADERS = ("periodo", "period", "fecha", "year", "año")
COLUMN_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,40}$")
NA = ("", "NA", "NAN", "..", "-")

# Columnas que entiende la aplicación (las demás se ignoran: aviso informativo).
KNOWN_COLUMNS = {
    "Y": "PIB real (nivel)", "Y_nsa": "PIB real sin desestacionalizar",
    "Y_proyeccion": "1 = año proyectado, no observado", "pi": "inflación", "pi_e": "inflación esperada",
    "i": "tasa de interés nominal (activa)", "i_pasiva": "tasa de depósitos",
    "i_pol": "tasa de política monetaria (D-32)", "efp": "prima de riesgo/tipo de cambio",
    "ln_tt": "términos de intercambio (desv. log)", "ss": "shock de oferta", "S": "tipo de cambio nominal",
    "q": "tipo de cambio real (desv. log)", "I": "inversión (FBKF)", "K": "stock de capital",
    "L": "empleo", "L_pot": "empleo potencial", "u": "tasa de desempleo",
    "K_pwt": "capital PWT", "L_pwt": "empleo PWT", "labsh_pwt": "participación del trabajo PWT",
    "delta_pwt": "depreciación PWT", "c_ratio": "consumo privado / PIB", "g_ratio": "consumo público / PIB",
    "inv_ratio": "inversión / PIB", "x_ratio": "exportaciones / PIB", "im_ratio": "importaciones / PIB",
    "C": "consumo privado", "G": "consumo público", "Itot": "formación bruta de capital",
    "X": "exportaciones", "IM": "importaciones",
}
# Columnas en fracción (0,05 = 5 %): si la mediana de |x| supera 1, casi seguro están en %.
FRACTION_COLUMNS = ("pi", "pi_e", "i", "i_pasiva", "i_pol", "u", "efp", "c_ratio", "g_ratio", "inv_ratio",
                    "x_ratio", "im_ratio", "labsh_pwt", "delta_pwt", "ln_tt", "q", "ss")
POSITIVE_COLUMNS = ("K", "L", "L_pot", "S", "I", "C", "G", "Itot", "X", "IM", "K_pwt", "L_pwt", "Y_nsa")
RANGES = {"labsh_pwt": (0.0, 1.0), "delta_pwt": (0.0, 0.3), "u": (0.0, 0.6)}
MAX_GROWTH = {"anual": 0.25, "trimestral": 0.15}          # |Δ ln Y| por periodo
MIN_YEARS = {"filtros": 10, "kalman": {"anual": 20, "trimestral": 40}, "production": 8}


class Report:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, level, stage, code, message, *, file=None, column=None, periods=None, hint=None):
        it = {"level": level, "stage": stage, "code": code, "message": message}
        if file:
            it["file"] = file
        if column:
            it["column"] = column
        if periods:
            it["periods"] = [str(p) for p in periods[:12]]
            if len(periods) > 12:
                it["periods"].append(f"… y {len(periods) - 12} más")
        if hint:
            it["hint"] = hint
        self.items.append(it)

    def error(self, *a, **k):
        self.add("error", *a, **k)

    def warn(self, *a, **k):
        self.add("warning", *a, **k)

    def info(self, *a, **k):
        self.add("info", *a, **k)


# --------------------------------------------------------------------------- 1. estructura

def _check_meta(meta: dict, rep: Report) -> None:
    for e in registry.check_country_meta(meta):
        rep.error("estructura", "country_schema", e, file="country.json")
    if not isinstance(meta, dict):
        return
    for freq, lst in (meta.get("breaks") or {}).items():
        if freq not in PERIODS_PER_YEAR or not isinstance(lst, list):
            rep.error("estructura", "breaks_format", f"Rupturas: frecuencia desconocida {freq!r}",
                      file="country.json", hint="Usa las claves 'anual' y 'trimestral'.")
            continue
        for b in lst:
            try:
                if parse_period(str(b))[1] != freq:
                    raise ValueError
            except ValueError:
                rep.error("estructura", "breaks_format", f"Ruptura no válida para '{freq}': {b!r}",
                          file="country.json", hint="Formato 2012 (anual) o 2011Q4 (trimestral).")
    since = (meta.get("regime") or {}).get("since") if isinstance(meta.get("regime"), dict) else None
    if since and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(since)):
        rep.error("estructura", "regime_date", f"Fecha de cambio de régimen no válida: {since!r}",
                  file="country.json", hint="Formato AAAA-MM-DD.")
    if meta.get("start_suggested"):
        try:
            parse_period(str(meta["start_suggested"]))
        except ValueError:
            rep.error("estructura", "start_format", "Año de inicio sugerido no válido: "
                      f"{meta['start_suggested']!r}", file="country.json")
    a = meta.get("alpha_suggested")
    if isinstance(a, (int, float)) and not isinstance(a, bool):
        if not 0 < a < 1:
            rep.error("estructura", "alpha_range", f"α = {a} debe estar entre 0 y 1",
                      file="country.json")
        elif not 0.15 <= a <= 0.8:
            rep.warn("plausibilidad", "alpha_unusual", f"α = {a} es inusual (lo habitual es 0,25–0,6)",
                     file="country.json")
    ps = meta.get("pi_star")
    if isinstance(ps, (int, float)) and not isinstance(ps, bool) and not -0.05 < ps < 0.5:
        rep.warn("plausibilidad", "pi_star_units", f"π* = {ps} parece fuera de rango",
                 file="country.json", hint="Se expresa en fracción: 0.05 = 5 %.")


def _scan_csv(name: str, text: str, rep: Report) -> bool:
    """Revisión previa al lector, con la fila y la columna de cada problema. True si es legible."""
    ok = True
    if len(text.encode("utf-8")) > MAX_CSV_BYTES:
        rep.error("estructura", "file_too_big", f"El fichero supera {MAX_CSV_BYTES // 1048576} MiB",
                  file=name)
        return False
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    meta = {}
    for ln in text.splitlines():
        if ln.startswith("#"):
            k, sep, v = ln[1:].partition(":")
            if sep:
                meta[k.strip().lower()] = v.strip()
    if not lines:
        rep.error("estructura", "empty", "El fichero no tiene datos", file=name)
        return False
    head = lines[0]
    if "," not in head and (";" in head or "\t" in head):
        rep.error("estructura", "separator", "El separador de columnas no es la coma",
                  file=name, hint="Guarda el CSV con coma como separador y punto decimal "
                                  "(en Excel: «CSV UTF-8 (delimitado por comas)» con configuración "
                                  "regional en inglés, o reemplaza ';' por ',' y ',' decimal por '.').")
        return False
    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    header = [h.strip() for h in rows[0]]
    if header[0].lower() not in PERIOD_HEADERS:
        rep.error("estructura", "period_header", "La primera columna debe llamarse 'periodo'",
                  file=name, column=header[0])
        ok = False
    cols = header[1:]
    if len(cols) > MAX_COLS:
        rep.error("estructura", "too_many_columns", f"Más de {MAX_COLS} columnas", file=name)
        ok = False
    dup = sorted({c for c in cols if cols.count(c) > 1})
    if dup:
        rep.error("estructura", "duplicate_columns", "Columnas repetidas: " + ", ".join(dup), file=name)
        ok = False
    for c in cols:
        if not COLUMN_NAME.match(c):
            rep.error("estructura", "column_name", f"Nombre de columna no válido: {c!r}", file=name,
                      hint="Letras, cifras y '_', empezando por una letra.")
            ok = False
    if "Y" not in cols:
        rep.error("estructura", "missing_Y", "Falta la columna Y (PIB real): es obligatoria",
                  file=name)
        ok = False
    if len(rows) - 1 > MAX_ROWS:
        rep.error("estructura", "too_many_rows", f"Más de {MAX_ROWS} filas", file=name)
        return False
    if len(rows) < 3:
        rep.error("estructura", "too_few_rows", "Hacen falta al menos dos periodos", file=name)
        return False
    seen, bad_per, bad_num, long_rows, freqs, t = {}, [], [], [], set(), []
    for n, r in enumerate(rows[1:], start=2):
        p = (r[0] if r else "").strip().upper()
        if len(r) > len(header):
            long_rows.append(p or f"fila {n}")
        try:
            tt, fr = parse_period(p)
            freqs.add(fr)
            t.append(tt)
        except ValueError:
            bad_per.append(f"fila {n}: {p!r}")
            continue
        seen.setdefault(p, []).append(n)
        for c, v in zip(cols, r[1:]):
            v = v.strip().replace(" ", "")
            if v.upper() in NA:
                continue
            try:
                if not math.isfinite(float(v)):
                    raise ValueError
            except ValueError:
                bad_num.append((c, p, v))
    if bad_per:
        rep.error("estructura", "period_format", "Periodos no válidos", file=name, periods=bad_per,
                  hint="Formato 1995 (anual) o 1995Q1 (trimestral). Una serie mensual "
                       "(1995-01, 1995M01) se sube desde el asistente de importación, que la "
                       "convierte en trimestral (D-33); no se pueden mezclar frecuencias.")
        ok = False
    if long_rows:
        rep.error("estructura", "row_length", "Filas con más valores que columnas", file=name,
                  periods=long_rows, hint="¿Hay comas decimales o un separador de miles?")
        ok = False
    if bad_num:
        by_col = {}
        for c, p, v in bad_num:
            by_col.setdefault(c, []).append(f"{p}: {v!r}")
        for c, lst in by_col.items():
            rep.error("estructura", "not_a_number", "Valores que no son números", file=name,
                      column=c, periods=lst, hint="Usa punto decimal y deja la celda vacía si "
                                                  "falta el dato.")
        ok = False
    dups = [p for p, ns in seen.items() if len(ns) > 1]
    if dups:
        rep.error("estructura", "duplicate_periods", "Periodos repetidos", file=name, periods=dups)
        ok = False
    if len(freqs) > 1:
        rep.error("estructura", "mixed_frequency", "Mezcla de periodos anuales y trimestrales",
                  file=name, hint="Usa un fichero para cada frecuencia.")
        return False
    if freqs and not dups and not bad_per:
        fr = freqs.pop()
        declared = meta.get("frecuencia")
        if declared and declared != fr:
            rep.error("estructura", "frequency_mismatch", f"La cabecera declara frecuencia "
                      f"{declared!r}, pero los periodos son {fr!r}", file=name)
            ok = False
        step = 1.0 / PERIODS_PER_YEAR[fr]
        d = np.diff(np.array(t))
        if np.any(d <= 0):
            rep.error("estructura", "unordered", "Los periodos no están en orden creciente",
                      file=name)
            ok = False
        else:
            holes = [rows[k + 2][0].strip() for k in np.flatnonzero(np.abs(d - step) > 1e-9)]
            if holes:
                rep.error("estructura", "missing_periods", "Faltan periodos después de estos "
                          "(deben ser consecutivos)", file=name, periods=holes,
                          hint="Añade las filas que faltan con las celdas vacías.")
                ok = False
    for key, what in (("fuente", "la fuente de los datos"), ("unidades", "las unidades")):
        if not meta.get(key):
            rep.error("estructura", f"missing_{key}", f"Falta la línea '# {key}:' con {what}",
                      file=name, hint="El asistente de importación la añade a partir de lo que "
                                      "escribas en sus campos.")
            ok = False
    return ok


def _check_Y(name: str, ds: Dataset, rep: Report) -> bool:
    y = ds.columns["Y"]
    fin = np.isfinite(y)
    if not fin.any():
        rep.error("estructura", "empty_Y", "La columna Y está vacía", file=name, column="Y")
        return False
    a, b = int(np.argmax(fin)), len(y) - int(np.argmax(fin[::-1]))
    holes = [ds.periods[k] for k in range(a, b) if not fin[k]]
    ok = True
    if holes:
        rep.error("estructura", "Y_gaps", "Y tiene huecos interiores", file=name, column="Y",
                  periods=holes, hint="Complétalos o recorta la serie: los filtros necesitan un "
                                      "tramo continuo.")
        ok = False
    nonpos = [ds.periods[k] for k in np.flatnonzero(fin & (y <= 0))]
    if nonpos:
        rep.error("estructura", "Y_nonpositive", "Y debe ser positivo (se usan logaritmos)",
                  file=name, column="Y", periods=nonpos)
        ok = False
    return ok


# --------------------------------------------------------------------------- 2. plausibilidad

def _first_token(v) -> str:
    return str(v).split()[0] if v not in (None, "") and str(v).split() else ""


# D-33 (c): columnas de flujo que deben ir desestacionalizadas y umbral del aviso, calibrado con
# Bolivia (Y ajustada: R² 0,12 y p = 0,30; Y_nsa: R² 0,36 y p = 0,0045)
SEASONAL_COLUMNS = ("Y", "C", "G", "I", "Itot", "X", "IM")
SEASONAL_R2, SEASONAL_P, SEASONAL_MIN_OBS = 0.25, 0.01, 12
# series largas (D-35, 16.2): con ≥ 40 variaciones, el ruido (p. ej. la inflación de los 90 en un
# PIB nominal) baja el R² aunque la estacionalidad sea evidente; basta R² ≥ 0,10 con p < 0,001
SEASONAL_LONG_N, SEASONAL_LONG_R2, SEASONAL_LONG_P = 40, 0.10, 0.001


def is_seasonal(t: dict | None) -> bool:
    """Criterio del aviso de estacionalidad (D-33; ampliado para series largas en D-35)."""
    if not t:
        return False
    return (t["r2"] >= SEASONAL_R2 and t["p"] < SEASONAL_P) or \
        (t["n"] >= SEASONAL_LONG_N and t["r2"] >= SEASONAL_LONG_R2 and t["p"] < SEASONAL_LONG_P)


def seasonal_test(periods: list[str], x: np.ndarray) -> dict | None:
    """Regresión de Δln x sobre ficticias de trimestre: parte de la varianza que explican (R²) y
    prueba F de que todas son iguales. None si hay menos de SEASONAL_MIN_OBS variaciones."""
    from scipy import stats
    q = np.array([int(p[-1]) for p in periods])
    with np.errstate(invalid="ignore", divide="ignore"):
        d = np.diff(np.log(np.where(x > 0, x, np.nan)))
    qq = q[1:]
    ok = np.isfinite(d)
    d, qq = d[ok], qq[ok]
    n = len(d)
    if n < SEASONAL_MIN_OBS or len(set(qq)) < 4:
        return None
    X = np.column_stack([(qq == k).astype(float) for k in (1, 2, 3, 4)])
    b, *_ = np.linalg.lstsq(X, d, rcond=None)
    ssr = float(np.sum((d - X @ b) ** 2))
    sst = float(np.sum((d - d.mean()) ** 2))
    if sst <= 0 or ssr <= 0:
        return None
    F = ((sst - ssr) / 3) / (ssr / (n - 4))
    return {"r2": 1 - ssr / sst, "F": F, "p": float(stats.f.sf(F, 3, n - 4)), "n": n,
            "amplitude": float(b.max() - b.min())}


def _seasonality(name: str, ds: Dataset, rep: Report) -> None:
    """Aviso si una serie trimestral de flujos parece sin desestacionalizar (D-33)."""
    for c in SEASONAL_COLUMNS:
        if c not in ds.columns:
            continue
        t = seasonal_test(ds.periods, ds.columns[c])
        if is_seasonal(t):
            rep.warn("plausibilidad", "seasonal",
                     f"{c} parece sin desestacionalizar: el trimestre del año explica el "
                     f"{100 * t['r2']:.0f} % de sus variaciones (prueba F, p = "
                     f"{t['p']:.3f}; diferencia media de hasta {100 * t['amplitude']:.1f} "
                     "puntos de crecimiento entre trimestres)".replace(".", ","),
                     file=name, column=c,
                     hint="Los filtros confundirían la estacionalidad con el ciclo. Sube la "
                          "serie desestacionalizada (la publican casi todos los institutos de "
                          "estadística) o, si quieres conservar la original, llámala "
                          f"{c}_nsa." if c == "Y" else
                          "Sube la serie desestacionalizada: la calibración y los filtros "
                          "confundirían la estacionalidad con el ciclo.")


def _plausibility(name: str, ds: Dataset, meta: dict, rep: Report) -> dict:
    col, per, fr = ds.columns, ds.periods, ds.frequency
    py = ds.per_year
    for c in col:
        if c not in KNOWN_COLUMNS:
            rep.info("plausibilidad", "unknown_column", "Columna desconocida: se ignorará",
                     file=name, column=c)
    if ds.synthetic:
        rep.warn("plausibilidad", "synthetic", "El fichero está marcado como SINTÉTICO: se "
                 "etiquetará así en toda la aplicación", file=name)
    for c in FRACTION_COLUMNS:
        if c in col and np.isfinite(col[c]).any():
            med = float(np.nanmedian(np.abs(col[c])))
            if med > 1:
                rep.warn("plausibilidad", "percent_units", f"Parece estar en % (mediana de |x| = "
                         f"{med:.3g}); la aplicación usa fracciones", file=name, column=c,
                         hint="Divide la columna por 100 (5 % → 0.05).")
    for c in POSITIVE_COLUMNS:
        if c in col:
            bad = [per[k] for k in np.flatnonzero(np.isfinite(col[c]) & (col[c] <= 0))]
            if bad:
                rep.warn("plausibilidad", "nonpositive", "Valores ≤ 0 en una serie que debe ser "
                         "positiva", file=name, column=c, periods=bad)
    for c, (lo, hi) in RANGES.items():
        if c in col:
            x = col[c]
            bad = [per[k] for k in np.flatnonzero(np.isfinite(x) & ((x <= lo) | (x >= hi)))]
            if bad:
                rep.warn("plausibilidad", "out_of_range", f"Valores fuera de ({lo}, {hi})",
                         file=name, column=c, periods=bad)
    # saltos del PIB
    y = col["Y"]
    g = np.diff(np.log(np.where(y > 0, y, np.nan)))
    big = [per[k + 1] for k in np.flatnonzero(np.isfinite(g) & (np.abs(g) > MAX_GROWTH[fr]))]
    if big:
        rep.warn("plausibilidad", "growth_outlier", f"Variaciones del PIB mayores del "
                 f"{MAX_GROWTH[fr]:.0%} en un periodo", file=name, column="Y", periods=big,
                 hint="¿Cambio de base o de unidades sin empalmar? Si es real (crisis, guerra), "
                      "márcalo como ruptura.")
    if fr == "trimestral":
        _seasonality(name, ds, rep)                    # D-33 (c)
    # huecos interiores en las demás columnas
    for c, x in col.items():
        if c in ("Y", "Y_proyeccion"):
            continue
        fin = np.isfinite(x)
        if fin.sum() < 2:
            if c in KNOWN_COLUMNS:
                rep.info("plausibilidad", "empty_column", "Columna vacía o con un solo dato",
                         file=name, column=c)
            continue
        a, b = int(np.argmax(fin)), len(x) - int(np.argmax(fin[::-1]))
        holes = [per[k] for k in range(a, b) if not fin[k]]
        if holes:
            rep.warn("plausibilidad", "column_gaps", "Huecos interiores: los métodos que usan "
                     "esta serie solo tomarán el último tramo continuo", file=name, column=c,
                     periods=holes)
    # identidades de la demanda
    if all(c in col for c in ("C", "G", "Itot", "X", "IM")):
        s = col["C"] + col["G"] + col["Itot"] + col["X"] - col["IM"]
        r = (s - y) / y
        fin = np.isfinite(r)
        if fin.any():
            big = [per[k] for k in np.flatnonzero(fin & (np.abs(r) > 0.10))]
            med = float(np.nanmedian(np.abs(r)))
            if med > 0.05 or big:
                rep.warn("plausibilidad", "demand_identity", f"Y ≠ C + G + I + X − IM (desviación "
                         f"mediana {med:.1%})", file=name, periods=big,
                         hint="En volúmenes encadenados la suma no es exacta (unos pocos %), "
                              "pero más del 5–10 % indica unidades o bases distintas.")
    ratios = ("c_ratio", "g_ratio", "inv_ratio", "x_ratio", "im_ratio")
    if all(c in col for c in ratios):
        s = col["c_ratio"] + col["g_ratio"] + col["inv_ratio"] + col["x_ratio"] - col["im_ratio"]
        bad = [per[k] for k in np.flatnonzero(np.isfinite(s) & (np.abs(s - 1) > 0.02))]
        if bad:
            rep.warn("plausibilidad", "ratio_identity", "Los ratios de demanda no suman 1 "
                     "(c + g + inv + x − im)", file=name, periods=bad,
                     hint="Comprueba que todos son fracciones del PIB nominal del mismo año.")
    # proyecciones
    if "Y_proyeccion" in col:
        pr = col["Y_proyeccion"]
        if np.any(np.isfinite(pr) & ~np.isin(pr, (0.0, 1.0))):
            rep.warn("plausibilidad", "projection_flag", "Y_proyeccion solo puede valer 0 o 1",
                     file=name, column="Y_proyeccion")
        flagged = np.flatnonzero(pr == 1)
        if flagged.size:
            if flagged[-1] != len(pr) - 1 or np.any(np.diff(flagged) != 1):
                rep.warn("plausibilidad", "projection_position", "Las proyecciones deben ser los "
                         "últimos periodos", file=name, column="Y_proyeccion")
            rep.info("plausibilidad", "projections", f"Contiene {flagged.size} periodos "
                     "PROYECTADOS (no observados)", file=name,
                     periods=[per[k] for k in flagged])
    # coherencia de la cabecera con country.json
    if isinstance(meta, dict):
        br = (meta.get("breaks") or {}).get(fr)
        if br is not None and "rupturas" in ds.meta:
            csv_b = [b.strip().upper() for b in ds.meta["rupturas"].split(",") if b.strip()]
            if csv_b != [str(b).upper() for b in br]:
                rep.warn("plausibilidad", "breaks_mismatch", "Las rupturas de la cabecera no "
                         "coinciden con las del país", file=name)
        pairs = (("inicio_sugerido", meta.get("start_suggested")),
                 ("alpha_sugerido", meta.get("alpha_suggested")))
        for key, val in pairs:
            if val is not None and key in ds.meta and fr == "anual":
                a, b = _first_token(ds.meta[key]), str(val)
                try:
                    same = float(a) == float(b)
                except ValueError:
                    same = a == b
                if not same:
                    rep.warn("plausibilidad", "header_mismatch", f"'{key}' de la cabecera ({a}) "
                             f"no coincide con el del país ({b})", file=name)
        kp = meta.get("kalman_phillips")
        if kp is not None and "kalman_phillips" in ds.meta:
            csv_kp = _first_token(ds.meta["kalman_phillips"]).lower() not in ("no", "false", "0")
            if csv_kp != kp:
                rep.warn("plausibilidad", "header_mismatch", "'kalman_phillips' de la cabecera no "
                         "coincide con el del país", file=name)
    # disponibilidad de métodos
    fin = np.isfinite(y)
    a, b = int(np.argmax(fin)), len(y) - int(np.argmax(fin[::-1]))
    n_y = b - a
    observed = n_y - int(np.sum(col["Y_proyeccion"][a:b] == 1)) if "Y_proyeccion" in col else n_y
    methods = {}
    min_f = MIN_YEARS["filtros"] * py
    methods["filtros"] = n_y >= min_f
    if not methods["filtros"]:
        rep.warn("plausibilidad", "short_sample", f"Solo {n_y} periodos con PIB: los filtros "
                 f"necesitan al menos {min_f}", file=name)
    if "L" in col and ("K" in col or "I" in col):
        cap = "K" if "K" in col else "I"
        both = np.isfinite(y) & np.isfinite(col["L"]) & np.isfinite(col[cap])
        methods["production"] = int(both.sum()) >= MIN_YEARS["production"]
        if not methods["production"]:
            rep.warn("plausibilidad", "production_short", "Menos de 8 periodos con PIB, empleo y "
                     "capital a la vez: no hay función de producción", file=name)
    else:
        methods["production"] = False
        rep.info("plausibilidad", "production_missing", "Sin empleo (L) y capital (K) o "
                 "inversión (I) no se puede usar la función de producción", file=name)
    min_k = MIN_YEARS["kalman"][fr]
    methods["kalman"] = n_y >= min_k
    if not methods["kalman"]:
        rep.warn("plausibilidad", "kalman_short", f"Solo {n_y} periodos: el filtro de Kalman "
                 f"es poco fiable con menos de {min_k}", file=name)
    methods["kalman_phillips"] = methods["kalman"] and "pi" in col
    has = [c for c in ("pi", "i") if c in col and np.isfinite(col[c]).any()]
    methods["route_B"] = len(has) == 2
    if not methods["route_B"]:
        rep.info("plausibilidad", "route_b_missing", "La vía B (inversión del modelo) necesita "
                 "inflación (pi) y tasa de interés (i)", file=name)
    return {"frequency": fr, "n": len(per), "first": per[0], "last": per[-1],
            "observed": observed, "columns": sorted(col), "methods": methods}


def _annual_vs_quarterly(datasets: dict, rep: Report) -> None:
    ann = [(n, d) for n, d in datasets.items() if d.frequency == "anual"
           and not np.any(d.columns.get("Y_proyeccion", np.zeros(1)) == 1)]   # solo observados
    qua = [(n, d) for n, d in datasets.items() if d.frequency == "trimestral"]
    for qn, q in qua:
        for an, a in ann:
            rel, years = [], []
            for k, p in enumerate(a.periods):
                idx = [j for j, qp in enumerate(q.periods) if qp.startswith(p + "Q")]
                if len(idx) == 4 and np.all(np.isfinite(q.columns["Y"][idx])) \
                        and np.isfinite(a.columns["Y"][k]):
                    rel.append(float(q.columns["Y"][idx].sum() / a.columns["Y"][k] - 1))
                    years.append(p)
            if not rel:
                continue
            med = float(np.median(rel))
            if abs(med) > 0.01:
                ratio = 1 + med
                hint = ("La suma de los trimestres es ≈ 4 veces el año: ¿la serie trimestral "
                        "está anualizada?" if 3.6 < ratio < 4.4 else
                        "¿Distinto año base o unidades (miles frente a millones)?")
                rep.warn("plausibilidad", "annual_quarterly", f"La suma de los trimestres de "
                         f"{qn} difiere de {an} en un {med:.1%} (mediana)", periods=years,
                         hint=hint)


# --------------------------------------------------------------------------- 3. modelo

def _model(name: str, ds: Dataset, rep: Report, methods: dict) -> dict:
    from engine.potential.api import route_c
    series = {"periodo": ds.periods}
    for c, x in ds.columns.items():
        series[c] = [float(v) if math.isfinite(v) else None for v in x]
    want = ["hp", "loglinear"] + (["production"] if methods.get("production") else [])
    try:
        res = route_c({"series": series, "meta": ds.meta, "methods": want})
    except (ValueError, KeyError) as exc:
        rep.warn("modelo", "route_c_failed", f"No se pudo calcular el PIB potencial: {exc}",
                 file=name)
        return {}
    out = {}
    for m, r in res["methods"].items():
        if "error" in r:
            rep.warn("modelo", "method_failed", f"{r['label']}: {r['error']}", file=name)
            continue
        gap = np.asarray(r["gap"], dtype=float)
        gmax = float(np.nanmax(np.abs(gap)))
        out[m] = {"gap_last": r["gap_last"], "gap_max_abs": gmax, "Y_P_last": r["Y_P_last"],
                  "last_period": r["last_period"]}
        if gmax > 0.20:
            k = int(np.nanargmax(np.abs(gap)))
            rep.warn("modelo", "gap_large", f"{r['label']}: brecha del {gap[k]:+.0%} en "
                     f"{res['periods'][k]}", file=name, periods=[res["periods"][k]],
                     hint="Una brecha mayor del 20 % suele indicar una ruptura sin marcar o un "
                          "error de unidades.")
    if "hp" in out and "production" in out:
        d = abs(out["hp"]["gap_last"] - out["production"]["gap_last"])
        if d > 0.10:
            rep.warn("modelo", "methods_disagree", f"El HP y la función de producción difieren en "
                     f"{d:.0%} en la brecha del último año", file=name,
                     hint="Revisa las series de empleo y capital.")
    return out


def _preset_checks(preset: dict, rep: Report) -> list[dict]:
    """Restricciones del modelo sobre una calibración de prueba (etapa 13.4)."""
    from engine.model.params import PARAM_NAMES, Params
    from engine.model.solver import solve
    vals = {k: e["value"] for k, e in preset.get("params", {}).items() if k in PARAM_NAMES}
    try:
        r = solve(Params(**vals), None, preset.get("mode", "flexible"))
    except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
        rep.warn("modelo", "preset_failed", f"La calibración no se puede resolver: {exc}",
                 file="calibration.json")
        return []
    for w in (preset.get("estimation") or {}).get("warnings", []):
        rep.warn("modelo", "calibration_warning", w, file="calibration.json")
    for n in r["notices"]:
        lvl = "warning" if n.get("severity") == "warning" else "info"
        rep.add(lvl, "modelo", n["code"], n["message"] + (f" (ec. {n['ref']})" if n.get("ref") else ""),
                file="calibration.json")
    return r["notices"]


# --------------------------------------------------------------------------- entrada

def validate_package(meta: dict, files: dict[str, str], preset: dict | None = None,
                     run_model: bool = True) -> dict:
    """Informe de verificación de un paquete (country.json + CSV). ``ok`` = sin errores."""
    rep = Report()
    _check_meta(meta, rep)
    csvs = {}
    for fname, text in files.items():
        stem, dot, ext = fname.rpartition(".")
        if ext == "csv" and registry.DATASET_NAME.match(stem):
            csvs[stem] = text
        elif fname not in registry.JSON_FILES:
            rep.error("estructura", "file_name", f"Nombre de fichero no permitido: {fname!r}",
                      hint="Las series se llaman anual.csv, trimestral.csv, … (minúsculas, "
                           "cifras y '_').")
    if not csvs:
        rep.error("estructura", "no_data", "El paquete no tiene ninguna serie CSV")
    default = meta.get("default_dataset") if isinstance(meta, dict) else None
    if default and csvs and default not in csvs:
        rep.error("estructura", "default_missing", f"La serie por defecto '{default}' no está "
                  "en el paquete", file="country.json")
    datasets, summary = {}, {}
    for stem, text in csvs.items():
        fname = f"{stem}.csv"
        if not _scan_csv(fname, text, rep):
            continue
        try:
            ds = parse_csv(text, stem)
        except ValueError as exc:                       # por si se escapa algo al escaneo
            rep.error("estructura", "unreadable", str(exc), file=fname)
            continue
        if not _check_Y(fname, ds, rep):
            continue
        if ds.meta.get("agregado_de", "").lower() == "mensual":     # D-33 (a)
            rep.info("estructura", "from_monthly", "Serie trimestral obtenida de datos mensuales "
                     f"({ds.meta.get('agregacion') or 'sin detalle'})", file=fname)
        datasets[stem] = ds
        summary[stem] = _plausibility(fname, ds, meta, rep)
    _annual_vs_quarterly(datasets, rep)
    model = {}
    if run_model and not any(i["level"] == "error" for i in rep.items):
        for stem, ds in datasets.items():
            if stem == default or len(datasets) == 1:
                model[stem] = _model(f"{stem}.csv", ds, rep, summary[stem]["methods"])
        if preset is not None:
            _preset_checks(preset, rep)
        else:
            rep.info("modelo", "no_calibration", "Sin calibración propia: las restricciones del "
                     "modelo se comprobarán si generas el preset del país")
    count = {lvl: sum(i["level"] == lvl for i in rep.items) for lvl in ("error", "warning", "info")}
    return {"ok": count["error"] == 0, "counts": count, "items": rep.items,
            "datasets": summary, "model": model}
