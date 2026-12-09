"""Series mensuales → trimestrales al importar un país (D-33, etapa 15.3).

El modelo y los métodos de la sección 5 trabajan con datos anuales o trimestrales
(engine/potential/data.py). Un CSV mensual se convierte aquí en trimestral antes de validarlo y
guardarlo; el paquete solo guarda el resultado trimestral, con la regla usada en su cabecera.

Reglas por columna:
  - flujos (Y, Y_nsa, C, G, I, Itot, X, IM): suma de los tres meses (por defecto) o media
    (si la serie es un índice, p. ej. un IGAE o un índice de volumen);
  - stocks (K, K_pwt): último mes del trimestre;
  - Y_proyeccion: 1 si algún mes del trimestre es proyectado;
  - el resto (tasas, inflación, ratios, ln_tt, q, efp, ss, S, L, u, …) y las columnas
    desconocidas: media de los tres meses (las desconocidas se señalan en el resumen).

Solo se usan trimestres completos: un trimestre con algún mes ausente se descarta entero, y un
valor vacío en cualquiera de sus meses deja vacío ese valor trimestral (no se rellena nada).
Las rupturas mensuales de la cabecera (# rupturas: 2011-11) pasan a su trimestre (2011Q4).
"""
from __future__ import annotations

import csv
import io
import math
import re

from engine.potential.data import parse_period

FLOW_COLUMNS = ("Y", "Y_nsa", "C", "G", "I", "Itot", "X", "IM")
STOCK_COLUMNS = ("K", "K_pwt")
MAX_COLUMNS = ("Y_proyeccion",)
FLOW_RULES = ("sum", "mean")
RULE_LABEL = {"sum": "suma", "mean": "media", "last": "último mes", "max": "máximo"}

# 2015-01, 2015-1, 2015M01, 2015M1 (también con m minúscula o barra: 2015/01)
_MONTH = re.compile(r"^\s*(\d{4})\s*(?:-|/|[Mm])\s*(\d{1,2})\s*$")
PERIOD_HEADERS = ("periodo", "period", "fecha", "year", "año")


class MonthlyError(ValueError):
    """Error explicable (mensaje en español) al leer un CSV mensual."""


def parse_month(s: str) -> tuple[int, int] | None:
    m = _MONTH.match(s or "")
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    if not 1 <= month <= 12:
        return None
    return year, month


def _data_lines(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]


def is_monthly(text: str) -> bool:
    """True si el primer periodo del CSV es un mes (2015-01, 2015M01…)."""
    lines = _data_lines(text)
    if len(lines) < 2:
        return False
    first = next(csv.reader([lines[1]]), [""])
    return parse_month(first[0] if first else "") is not None


def rule_for(column: str, flows: str = "sum") -> str:
    if column in FLOW_COLUMNS:
        return flows
    if column in STOCK_COLUMNS:
        return "last"
    if column in MAX_COLUMNS:
        return "max"
    return "mean"


def _to_float(x: str) -> float:
    x = (x or "").strip().replace(" ", "")
    if x == "" or x.upper() in ("NA", "NAN", "..", "-"):
        return math.nan
    try:
        return float(x)
    except ValueError:
        raise MonthlyError(f"Valor no numérico: {x!r}") from None


def _fmt(v: float) -> str:
    return "" if math.isnan(v) else f"{v:.10g}"


def _quarter_of(year: int, month: int) -> str:
    return f"{year}Q{(month - 1) // 3 + 1}"


def map_break(b: str) -> str:
    """Ruptura de la cabecera → periodo trimestral (2011-11 → 2011Q4; 2011Q4 y 2012 no cambian)."""
    ym = parse_month(b)
    if ym:
        return _quarter_of(*ym)
    parse_period(b)                      # anual o trimestral: se deja tal cual (o error)
    return b.strip().upper()


def aggregate(text: str, flows: str = "sum") -> tuple[str, dict]:
    """CSV mensual → (CSV trimestral, resumen). Lanza MonthlyError si no se puede convertir.

    El resumen dice qué regla se aplicó a cada columna, cuántos meses y trimestres hay, qué
    trimestres incompletos se descartaron y cómo se trasladaron las rupturas."""
    if flows not in FLOW_RULES:
        raise MonthlyError(f"Regla para los flujos no válida: {flows!r} (suma o media)")
    head = [ln for ln in text.splitlines() if ln.startswith("#")]
    lines = _data_lines(text)
    rows = list(csv.reader(io.StringIO("\n".join(lines))))
    if len(rows) < 2:
        raise MonthlyError("El fichero no tiene datos")
    header = [h.strip() for h in rows[0]]
    if header[0].lower() not in PERIOD_HEADERS:
        raise MonthlyError("La primera columna debe llamarse 'periodo'")
    cols = header[1:]
    values: dict[tuple[int, int], list[float]] = {}
    bad, dup = [], []
    for n, r in enumerate(rows[1:], start=2):
        p = (r[0] if r else "").strip()
        ym = parse_month(p)
        if ym is None:
            bad.append(p or f"fila {n}")
            continue
        if ym in values:
            dup.append(p)
            continue
        cells = r[1:] + [""] * (len(cols) - len(r) + 1)
        try:
            values[ym] = [_to_float(v) for v in cells[:len(cols)]]
        except MonthlyError as e:
            raise MonthlyError(f"Periodo {p}: {e}") from None
    if bad:
        raise MonthlyError("Periodos que no son meses: " + ", ".join(bad[:5])
                           + (" …" if len(bad) > 5 else "")
                           + " (se espera 2015-01 o 2015M01; no se pueden mezclar frecuencias)")
    if dup:
        raise MonthlyError("Meses repetidos: " + ", ".join(dup[:5]) + (" …" if len(dup) > 5 else ""))
    months = sorted(values)
    first_q = (months[0][0], (months[0][1] - 1) // 3)
    last_q = (months[-1][0], (months[-1][1] - 1) // 3)

    rules = {c: rule_for(c, flows) for c in cols}
    out_rows, dropped, nan_cells = [], [], 0
    y, q = first_q
    while (y, q) <= last_q:
        ms = [(y, 3 * q + k) for k in (1, 2, 3)]
        label = f"{y}Q{q + 1}"
        if all(m in values for m in ms):
            agg = []
            for j, c in enumerate(cols):
                xs = [values[m][j] for m in ms]
                if any(math.isnan(x) for x in xs):
                    v = math.nan
                    if not all(math.isnan(x) for x in xs):
                        nan_cells += 1
                elif rules[c] == "sum":
                    v = xs[0] + xs[1] + xs[2]
                elif rules[c] == "last":
                    v = xs[2]
                elif rules[c] == "max":
                    v = max(xs)
                else:
                    v = (xs[0] + xs[1] + xs[2]) / 3.0
                agg.append(v)
            out_rows.append([label] + [_fmt(v) for v in agg])
        else:
            dropped.append(label)
            out_rows.append([label] + [""] * len(cols))       # hueco; se quita si es extremo
        q += 1
        if q == 4:
            y, q = y + 1, 0
    # los trimestres incompletos de los extremos se quitan sin más; los interiores quedan como fila
    # vacía (la validación señala los huecos por columna; en Y bloquea el guardado)
    while out_rows and out_rows[0][0] in dropped:
        out_rows.pop(0)
    while out_rows and out_rows[-1][0] in dropped:
        out_rows.pop()
    if not out_rows:
        raise MonthlyError("No hay ningún trimestre completo (hacen falta los tres meses)")
    inner = [d for d in dropped if out_rows[0][0] < d < out_rows[-1][0]]

    breaks_map = {}
    new_head = []
    for ln in head:
        k, sep, v = ln[1:].partition(":")
        key = k.strip().lower()
        if sep and key == "rupturas":
            mapped = []
            for b in (x.strip() for x in v.split(",")):
                if not b:
                    continue
                try:
                    qb = map_break(b)
                except ValueError:
                    raise MonthlyError(f"Ruptura no válida en la cabecera: {b!r}") from None
                if qb != b.upper():
                    breaks_map[b] = qb
                if qb not in mapped:
                    mapped.append(qb)
            new_head.append(f"# rupturas: {', '.join(mapped)}")
        elif sep and key in ("agregado_de", "agregacion"):
            continue
        else:
            new_head.append(ln)
    flows_label = RULE_LABEL[flows]
    by_rule = {}
    for c in cols:
        by_rule.setdefault(RULE_LABEL[rules[c]], []).append(c)
    new_head.append("# agregado_de: mensual")
    new_head.append("# agregacion: " + "; ".join(f"{lab}: {' '.join(cs)}"
                                                 for lab, cs in by_rule.items()))
    body = io.StringIO()
    w = csv.writer(body, lineterminator="\n")
    w.writerow(["periodo"] + cols)
    w.writerows(out_rows)
    unknown = [c for c in cols if rules[c] == "mean" and not _known(c)]
    summary = {
        "months": len(months),
        "first_month": f"{months[0][0]}-{months[0][1]:02d}",
        "last_month": f"{months[-1][0]}-{months[-1][1]:02d}",
        "quarters": len(out_rows),
        "first": out_rows[0][0],
        "last": out_rows[-1][0],
        "flows": flows,
        "flows_label": flows_label,
        "rules": {c: rules[c] for c in cols},
        "by_rule": by_rule,
        "dropped_edges": [d for d in dropped if d not in inner],
        "dropped_inner": inner,
        "partial_nan": nan_cells,
        "unknown": unknown,
        "breaks": breaks_map,
    }
    return "\n".join(new_head + [body.getvalue().rstrip("\n")]) + "\n", summary


def _known(column: str) -> bool:
    from .validate import KNOWN_COLUMNS          # import diferido: validate importa este módulo
    return column in KNOWN_COLUMNS


def summary_text(s: dict) -> list[str]:
    """Resumen legible (español) de una agregación, para la interfaz y el informe."""
    out = [f"Serie mensual {s['first_month']} – {s['last_month']} ({s['months']} meses) convertida "
           f"en trimestral {s['first']} – {s['last']} ({s['quarters']} trimestres)."]
    for lab, cs in s["by_rule"].items():
        out.append(f"{lab.capitalize()}: {', '.join(cs)}.")
    if s["dropped_edges"]:
        out.append("Trimestres incompletos descartados en los extremos: "
                   + ", ".join(s["dropped_edges"]) + ".")
    if s["dropped_inner"]:
        out.append("Trimestres incompletos en medio de la serie (quedan como fila vacía): "
                   + ", ".join(s["dropped_inner"]) + ".")
    if s["partial_nan"]:
        out.append(f"{s['partial_nan']} valores trimestrales quedan vacíos porque falta algún mes.")
    if s["unknown"]:
        out.append("Columnas que la aplicación no conoce, promediadas: " + ", ".join(s["unknown"]) + ".")
    for m, q in s["breaks"].items():
        out.append(f"Ruptura {m} → {q}.")
    return out
