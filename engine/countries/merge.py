"""Fusión por periodo de datos importados en una serie de un país (D-35, etapa 16.3).

`preview(existing, imported)` compara la serie guardada (CSV de la aplicación) con la importada
(salida de `mapping.build_csv`) columna por columna: periodos nuevos, solapamiento, valores que
difieren y cociente de niveles (otra base o escala). `merge(...)` aplica un modo por columna:

  - fill     rellenar huecos (por defecto, decisión del usuario): lo existente no se toca;
  - replace  reemplazar: lo importado gana donde tiene dato;
  - splice   empalmar: lo importado se reescala con el cociente existente/importado **en la
             unión** (suma del primer año común para los periodos anteriores, del último para los
             posteriores; error 65) y rellena los huecos (retropolación por tasas de variación);
  - skip     no importar esa columna.

Las celdas existentes se conservan **como texto, sin reescribirlas**: una serie a la que no se
importa nada queda idéntica byte a byte. Cada importación deja en la cabecera una línea
`# importado_N: col=…; periodos=…; modo=…; origen=…; fecha=…`, con la que `strip_imports` quita lo
importado (comprobación de Bolivia, `fetch_bolivia build --check`) y `reapply_imports` lo vuelve
a aplicar sobre una serie regenerada (`fetch_bolivia build`).
"""
from __future__ import annotations

import csv
import io
import math
import re
import statistics

from engine.potential.data import parse_period

from .package import csv_frequency

MODES = {"fill": "rellenar huecos", "replace": "reemplazar", "splice": "empalmar",
         "skip": "no importar"}
SPLICE_COLUMNS = ("Y", "Y_nsa", "C", "G", "I", "Itot", "X", "IM", "K", "L", "L_pot")
LEVEL_GAP = 0.02            # |cociente − 1| a partir del cual los niveles «difieren»
IMPORT_KEY = re.compile(r"^importado_(\d+)$")


class MergeError(ValueError):
    """Error explicable (mensaje en español) al fusionar."""


# --------------------------------------------------------------------------- lectura como texto

class _Csv:
    """CSV de la aplicación leído como texto: cabecera, columnas y celdas por periodo."""

    def __init__(self, text: str):
        self.head = [ln for ln in text.splitlines() if ln.startswith("#")]
        body = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        if not body:
            raise MergeError("La serie no tiene datos")
        rows = list(csv.reader(body))
        self.first = rows[0][0]
        self.cols = [c.strip() for c in rows[0][1:]]
        self.order: list[str] = []
        self.cells: dict[str, dict[str, str]] = {}
        for r in rows[1:]:
            p = r[0].strip().upper()
            self.order.append(p)
            self.cells[p] = {c: (r[k + 1].strip() if k + 1 < len(r) else "")
                             for k, c in enumerate(self.cols)}
        self.freq = csv_frequency(text)
        self.trailing_newline = text.endswith("\n")

    def value(self, p: str, c: str) -> float | None:
        s = self.cells.get(p, {}).get(c, "")
        if s == "" or s.upper() in ("NA", "NAN", "..", "-"):
            return None
        try:
            v = float(s)
        except ValueError:
            return None
        return v if math.isfinite(v) else None

    def render(self) -> str:
        order = sorted(self.order, key=lambda p: parse_period(p)[0])
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow([self.first] + self.cols)
        for p in order:
            w.writerow([p] + [self.cells[p].get(c, "") for c in self.cols])
        out = "\n".join(self.head + [buf.getvalue().rstrip("\n")])
        return out + ("\n" if self.trailing_newline else "")


def _fmt(v: float) -> str:
    return f"{v:.10g}"


def _ranges(periods: list[str]) -> str:
    """['1990Q1','1990Q2','1991Q1'] → '1990Q1..1990Q2,1991Q1' (tramos consecutivos)."""
    if not periods:
        return ""
    ps = sorted(periods, key=lambda p: parse_period(p)[0])
    step = {"anual": 1.0, "trimestral": 0.25, "mensual": 1 / 12}[parse_period(ps[0])[1]]
    out, a, prev = [], ps[0], ps[0]
    for p in ps[1:]:
        if abs(parse_period(p)[0] - parse_period(prev)[0] - step) > 1e-6:
            out.append(a if a == prev else f"{a}..{prev}")
            a = p
        prev = p
    out.append(a if a == prev else f"{a}..{prev}")
    return ",".join(out)


def _expand(ranges: str, universe: list[str]) -> list[str]:
    keep = []
    for part in [x.strip() for x in ranges.split(",") if x.strip()]:
        a, _, b = part.partition("..")
        ta, tb = parse_period(a)[0], parse_period(b or a)[0]
        keep += [p for p in universe if ta - 1e-9 <= parse_period(p)[0] <= tb + 1e-9]
    return keep


def _origin(imp: _Csv) -> dict:
    """Origen de cada columna según la cabecera de build_csv (columnas_importadas)."""
    line = next((ln for ln in imp.head if ln[1:].partition(":")[0].strip() == "columnas_importadas"),
                "")
    src = next((ln[1:].partition(":")[2].strip() for ln in imp.head
                if ln[1:].partition(":")[0].strip() == "importado_de"), "")
    out = {}
    for part in line.partition(":")[2].split(";"):
        c, arrow, rest = part.strip().partition("←")
        if arrow:
            out[c.strip()] = (rest.strip() + (f" de {src}" if src else "")).replace(";", ",")
    return out


# --------------------------------------------------------------------------- vista previa

def _compare(ex: _Csv, imp: _Csv, c: str) -> dict:
    periods = imp.order
    have = [p for p in periods if imp.value(p, c) is not None]
    exists = c in ex.cols
    new_cells = [p for p in have if not exists or ex.value(p, c) is None]
    overlap = [p for p in have if exists and ex.value(p, c) is not None]
    differ = [p for p in overlap
              if abs(ex.value(p, c) - imp.value(p, c)) > 1e-9 * max(1.0, abs(ex.value(p, c)))]
    ratios = [ex.value(p, c) / imp.value(p, c) for p in overlap if imp.value(p, c) not in (0, None)]
    ratio = statistics.median(ratios) if ratios else None
    spread = (max(ratios) / min(ratios) - 1) if len(ratios) > 1 and min(ratios) > 0 else None
    warnings = []
    mode = "fill"
    if ratio is not None and abs(ratio - 1) > LEVEL_GAP and c in SPLICE_COLUMNS:
        mode = "skip"   # D-35: no se mezclan niveles distintos sin una elección explícita
        warnings.append(f"En los {len(overlap)} periodos comunes, lo existente es {ratio:.4g} veces "
                        "lo importado (otra base, escala, precios corrientes o "
                        "desestacionalización): «rellenar» mezclaría niveles distintos, por eso se "
                        "propone «no importar». Elige «empalmar» o guárdala como serie aparte")
    elif differ:
        warnings.append(f"{len(differ)} de {len(overlap)} valores comunes difieren: con «rellenar» "
                        "se conservan los existentes")
    new_periods = [p for p in periods if p not in ex.cells and imp.value(p, c) is not None]
    sf = splice_factors(ex, imp, c) if c in SPLICE_COLUMNS else None
    return {"column": c, "exists": exists, "n_import": len(have), "n_new_cells": len(new_cells),
            "n_overlap": len(overlap), "n_differ": len(differ), "ratio": ratio,
            "ratio_spread": spread, "new_periods": _ranges(new_periods),
            "can_splice": c in SPLICE_COLUMNS and bool(ratios) and sf is not None,
            "splice": sf, "default_mode": mode, "warnings": warnings}


PER_YEAR = {"anual": 1, "trimestral": 4, "mensual": 12}


def splice_factors(ex: _Csv, imp: _Csv, c: str) -> dict | None:
    """Factores de empalme en la unión (error 65): cociente existente/importado de la suma del
    primer año común («before», para los periodos anteriores al solapamiento) y del último
    («after», para los posteriores). Con un año entero las estaciones se compensan; la mediana de
    todo el solapamiento dejaba un salto de nivel cuando las dos bases crecen distinto."""
    common = sorted(p for p in imp.order if imp.value(p, c) is not None
                    and c in ex.cols and ex.value(p, c) is not None)
    if not common:
        return None
    k = min(PER_YEAR.get(imp.freq, 1), len(common))

    def ratio(ps):
        den = sum(imp.value(p, c) for p in ps)
        return sum(ex.value(p, c) for p in ps) / den if den else None
    before, after = ratio(common[:k]), ratio(common[-k:])
    if before is None or after is None or before <= 0 or after <= 0:
        return None
    return {"before": before, "after": after, "first": common[0], "last": common[-1],
            "periods_before": f"{common[0]}..{common[k - 1]}" if k > 1 else common[0],
            "periods_after": f"{common[-k]}..{common[-1]}" if k > 1 else common[-1]}


def preview(existing: str | None, imported: str) -> dict:
    """Comparación columna por columna (sin escribir nada)."""
    imp = _Csv(imported)
    if existing is None:
        return {"new_series": True, "frequency": imp.freq,
                "columns": [{"column": c, "exists": False, "n_import": sum(
                    imp.value(p, c) is not None for p in imp.order), "n_new_cells": sum(
                    imp.value(p, c) is not None for p in imp.order), "n_overlap": 0, "n_differ": 0,
                    "ratio": None, "ratio_spread": None, "new_periods": "", "can_splice": False,
                    "splice": None,
                    "default_mode": "fill", "warnings": []} for c in imp.cols],
                "warnings": []}
    ex = _Csv(existing)
    if ex.freq != imp.freq:
        raise MergeError(f"La serie guardada es {ex.freq} y la importada {imp.freq}: guárdala "
                         "como serie aparte")
    cols = [_compare(ex, imp, c) for c in imp.cols]
    warnings = []
    allp = sorted(set(ex.order) | {p for p in imp.order if any(imp.value(p, c) is not None
                                                               for c in imp.cols)},
                  key=lambda p: parse_period(p)[0])
    step = {"anual": 1.0, "trimestral": 0.25, "mensual": 1 / 12}.get(ex.freq or "anual", 1.0)
    gaps = [(a, b) for a, b in zip(allp, allp[1:])
            if parse_period(b)[0] - parse_period(a)[0] > step + 1e-6]
    if gaps:
        a, b = gaps[0]
        warnings.append(f"Quedaría un hueco de periodos entre {a} y {b}: la verificación lo "
                        "marcará como error")
    return {"new_series": False, "frequency": ex.freq, "columns": cols, "warnings": warnings,
            "existing": {"first": min(ex.order, key=lambda p: parse_period(p)[0]),
                         "last": max(ex.order, key=lambda p: parse_period(p)[0]),
                         "columns": ex.cols}}


# --------------------------------------------------------------------------- fusión

def _next_import_n(head: list[str]) -> int:
    ns = [int(m.group(1)) for ln in head
          if (m := IMPORT_KEY.match(ln[1:].partition(":")[0].strip()))]
    return max(ns, default=0) + 1


def merge(existing: str | None, imported: str, modes: dict | None = None, *,
          date: str = "", note: str = "") -> tuple[str, dict]:
    """Fusiona `imported` en `existing` (o crea la serie si es None). Devuelve (texto, informe)."""
    imp = _Csv(imported)
    modes = dict(modes or {})
    for c, m in modes.items():
        if m not in MODES:
            raise MergeError(f"Modo no válido para {c}: {m!r}")
    origin = _origin(imp)
    if existing is None:
        ex = _Csv(imported)
        ex.cols = [c for c in imp.cols if modes.get(c, "fill") != "skip"]
        if not ex.cols:
            raise MergeError("No queda ninguna columna para importar")
        touched = {c: [p for p in imp.order if imp.value(p, c) is not None] for c in ex.cols}
        report = {"new_series": True, "columns": {c: {"mode": "fill", "cells": len(v)}
                                                  for c, v in touched.items()}}
    else:
        ex = _Csv(existing)
        if ex.freq != imp.freq:
            raise MergeError(f"La serie guardada es {ex.freq} y la importada {imp.freq}")
        touched, report = {}, {"new_series": False, "columns": {}}
        for c in imp.cols:
            mode = modes.get(c, "fill")
            if mode == "skip":
                report["columns"][c] = {"mode": "skip", "cells": 0}
                continue
            factor = 1.0
            if mode == "splice":
                info = _compare(ex, imp, c)
                if not info["can_splice"]:
                    raise MergeError(f"No se puede empalmar {c}: hace falta una columna de niveles "
                                     "con periodos comunes")
                sf = info["splice"]
            if c not in ex.cols:
                ex.cols.append(c)
                for p in ex.order:
                    ex.cells[p][c] = ""
            cells = []
            for p in imp.order:
                v = imp.value(p, c)
                if v is None:
                    continue
                if p not in ex.cells:
                    ex.order.append(p)
                    ex.cells[p] = {k: "" for k in ex.cols}
                cur = ex.value(p, c)
                if mode == "splice":
                    factor = sf["before"] if p < sf["first"] else sf["after"]
                if cur is None or mode == "replace":
                    new = _fmt(v * factor)
                    if ex.cells[p].get(c, "") != new:
                        ex.cells[p][c] = new
                        cells.append(p)
            touched[c] = cells
            report["columns"][c] = {"mode": mode, "cells": len(cells)}
            if mode == "splice":
                used = {("before" if p < sf["first"] else "after") for p in cells}
                report["columns"][c].update(factor=sf["before"] if "before" in used else sf["after"],
                                            factors={k: sf[k] for k in sorted(used)})
    n = _next_import_n(ex.head if existing is not None else [])
    if existing is None:
        ex.head = [ln for ln in imp.head]
    for c, ps in touched.items():
        if not ps:
            continue
        mode = report["columns"][c]["mode"]
        extra = ""
        if mode == "splice":
            fs = report["columns"][c]["factors"]
            extra = " × " + " / ".join(f"{fs[k]:.6g}" + (f" ({'antes' if k == 'before' else 'después'})"
                                                          if len(fs) > 1 else "") for k in fs)
        parts = [f"col={c}", f"periodos={_ranges(ps)}", f"modo={mode}{extra}"]
        if origin.get(c):
            parts.append(f"origen={origin[c]}")
        if note:
            parts.append(f"nota={note.replace(';', ',')}")
        if date:
            parts.append(f"fecha={date}")
        ex.head.append(f"# importado_{n}: " + "; ".join(parts))
        n += 1
    if not any(touched.values()):
        raise MergeError("La importación no añade ningún dato: todo lo importado ya estaba o "
                         "elegiste no importar")
    report["n_cells"] = sum(len(v) for v in touched.values())
    return ex.render(), report


# --------------------------------------------------------------------------- deshacer y reaplicar

def import_entries(text: str) -> list[dict]:
    """Líneas `# importado_N` de un CSV → [{n, col, periodos, modo, …}]."""
    out = []
    for ln in text.splitlines():
        if not ln.startswith("#"):
            continue
        k, _, v = ln[1:].partition(":")
        m = IMPORT_KEY.match(k.strip())
        if not m:
            continue
        e = {"n": int(m.group(1)), "line": ln}
        for part in v.split(";"):
            a, eq, b = part.strip().partition("=")
            if eq:
                e[a.strip()] = b.strip()
        out.append(e)
    return out


def strip_imports(text: str) -> tuple[str, list[dict]]:
    """Quita lo importado (celdas, columnas nuevas, filas que quedan vacías y líneas de cabecera).

    Si alguna importación reemplazó valores existentes (modo replace o splice sobre celdas que ya
    tenían dato) no se puede restaurar el original: el texto resultante no coincidirá con la
    descarga, y eso es lo que tiene que decir la comprobación."""
    entries = import_entries(text)
    if not entries:
        return text, []
    ex = _Csv(text)
    for e in entries:
        c = e.get("col")
        if c not in ex.cols:
            continue
        for p in _expand(e.get("periodos", ""), ex.order):
            ex.cells[p][c] = ""
    empty_cols = [c for c in ex.cols if all(ex.cells[p][c] == "" for p in ex.order)]
    imported_cols = {e.get("col") for e in entries}
    ex.cols = [c for c in ex.cols if not (c in empty_cols and c in imported_cols)]
    ex.order = [p for p in ex.order if any(ex.cells[p].get(c, "") != "" for c in ex.cols)]
    ex.head = [ln for ln in ex.head if not IMPORT_KEY.match(ln[1:].partition(":")[0].strip())]
    return ex.render(), entries


def reapply_imports(new_text: str, old_text: str) -> str:
    """Vuelve a poner sobre `new_text` (serie regenerada) lo importado en `old_text`."""
    entries = import_entries(old_text)
    if not entries:
        return new_text
    old = _Csv(old_text)
    new = _Csv(new_text)
    for e in entries:
        c = e.get("col")
        if c not in old.cols:
            continue
        mode = (e.get("modo") or "fill").split()[0]
        if c not in new.cols:
            new.cols.append(c)
            for p in new.order:
                new.cells[p][c] = ""
        for p in _expand(e.get("periodos", ""), old.order):
            s = old.cells[p].get(c, "")
            if s == "":
                continue
            if p not in new.cells:
                new.order.append(p)
                new.cells[p] = {k: "" for k in new.cols}
            if new.cells[p].get(c, "") == "" or mode in ("replace", "splice"):
                new.cells[p][c] = s
        new.head.append(e["line"])
    return new.render()
