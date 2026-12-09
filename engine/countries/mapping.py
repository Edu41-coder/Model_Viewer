"""Correspondencia de columnas y unidades del importador (D-35, etapa 16.2).

`propose(table)` sugiere, para cada serie de una tabla leída por `tabular`, a qué columna de la
aplicación corresponde (Y, C, pi, i…) o «ignorar», con la escala y la transformación que hacen
falta, el motivo y los avisos. El usuario la confirma o la corrige (asistente, 16.4).

`build_csv(table, mapping, ...)` aplica la correspondencia confirmada y devuelve un CSV con el
formato de la aplicación (`periodo,Y,…`, tasas en fracción). Si la tabla es mensual, se agrega a
trimestral con las reglas de D-33 (`monthly.aggregate`).

Nada se aplica sin confirmación: la propuesta es solo eso.
"""
from __future__ import annotations

import io
import csv
import math
import re
import statistics
import unicodedata
from dataclasses import asdict, dataclass, field

from . import monthly
from .periods import PeriodResult, interpret
from .tabular import Table
from .validate import FRACTION_COLUMNS, KNOWN_COLUMNS

LEVEL_COLUMNS = ("Y", "Y_nsa", "C", "G", "I", "Itot", "X", "IM", "K", "L", "L_pot", "S")
TRANSFORMS = (None, "yoy", "period")
TRANSFORM_LABEL = {None: "ninguna", "yoy": "variación interanual del índice",
                   "period": "variación respecto al periodo anterior"}


class MappingError(ValueError):
    """Error explicable (mensaje en español) al aplicar una correspondencia."""


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


# --------------------------------------------------------------------------- contexto de la tabla

def table_context(table: Table) -> dict:
    """Lo que dicen el título y las notas: precios corrientes/constantes, %, variaciones, escala."""
    text = norm(" ".join(table.title + table.notes[:3]))
    ctx = {
        "nominal": bool(re.search(r"precios corrientes|valores corrientes|current prices|nominal", text)),
        "real": bool(re.search(r"precios constantes|constant prices|volumen|encadenad|chained|real\b",
                               text)),
        "growth": bool(re.search(r"variacion|crecimiento|growth|tasa de variacion|% change", text)),
        "percent": bool(re.search(r"porcentaje|percent|\(%\)|en %", text)),
        "index": bool(re.search(r"\bindice\b|\bindex\b|base \d{4}\s*=\s*100", text)),
        "seasonal_adjusted": bool(re.search(r"desestacionaliz|seasonally adjusted|\bsa\b", text)),
        "magnitude": next((w for w in ("miles de millones", "millones", "miles", "billones")
                           if w in text), None),
        "base_year": next(iter(re.findall(r"(?:bolivianos|precios|base)\s+(?:de\s+)?((?:19|20)\d\d)",
                                          text)), None),
    }
    ctx["cumulative"] = ctx["growth"] and "acumulad" in text
    return ctx


# --------------------------------------------------------------------------- reglas por nombre

# (columna destino, patrones que deben aparecer (todos), patrones que no deben, motivo)
RULES: list[tuple[str | None, tuple[str, ...], tuple[str, ...], str]] = [
    (None, ("pib a precios basicos",), (), "PIB a precios básicos: el modelo usa el PIB a precios de mercado"),
    (None, ("variacion de existencias",), (), "Variación de existencias: el modelo no la usa por separado"),
    (None, ("servicios bancarios imputados",), (), "Partida de ajuste de las cuentas"),
    (None, ("impuestos",), (), "Impuestos indirectos: componente del PIB por el lado de la oferta"),
    ("pi_e", ("expectativ", "inflacion"), (), "Expectativas de inflación"),
    ("Y", ("pib",), ("per capita", "deflactor"), "PIB a precios de mercado"),
    ("Y", ("producto interno bruto",), ("per capita", "deflactor"), "Producto interno bruto"),
    ("Y", ("gdp",), ("per capita", "deflator"), "GDP"),
    ("C", ("consumo", "hogar"), (), "Consumo final de los hogares"),
    ("C", ("consumo", "privad"), (), "Consumo privado"),
    ("C", ("household", "consumption"), (), "Household consumption"),
    ("G", ("consumo", "administracion publica"), (), "Consumo final del gobierno"),
    ("G", ("consumo", "gobierno"), (), "Consumo del gobierno"),
    ("G", ("consumo", "public"), (), "Consumo público"),
    ("G", ("government", "consumption"), (), "Government consumption"),
    ("I", ("formacion bruta de capital fijo",), (), "Formación bruta de capital fijo (FBKF)"),
    ("I", ("fbkf",), (), "FBKF"),
    ("I", ("fixed capital",), (), "Gross fixed capital formation"),
    ("Itot", ("formacion bruta de capital",), ("fijo",), "Formación bruta de capital (con existencias)"),
    ("Itot", ("gross capital formation",), ("fixed",), "Gross capital formation"),
    ("X", ("exportacion",), (), "Exportaciones de bienes y servicios"),
    ("X", ("export",), (), "Exports"),
    ("IM", ("importacion",), ("derechos",), "Importaciones de bienes y servicios"),
    ("IM", ("import",), ("dut",), "Imports"),
    ("pi", ("inflacion",), (), "Inflación"),
    ("pi", ("inflation",), (), "Inflation"),
    ("pi", ("indice de precios al consumidor",), (), "Índice de precios al consumidor (IPC)"),
    ("pi", ("ipc",), (), "IPC"),
    ("pi", ("consumer price",), (), "Consumer price index"),
    ("i_pol", ("tasa de politica",), (), "Tasa de política monetaria"),
    ("i_pol", ("tasa de referencia",), (), "Tasa de referencia del banco central"),
    ("i_pol", ("policy rate",), (), "Policy rate"),
    ("i_pasiva", ("pasiva",), (), "Tasa pasiva (depósitos)"),
    ("i_pasiva", ("tasa", "deposito"), (), "Tasa de depósitos"),
    ("i_pasiva", ("deposit rate",), (), "Deposit rate"),
    ("i", ("activa",), (), "Tasa activa (préstamos)"),
    ("i", ("tasa", "prestamo"), (), "Tasa de préstamos"),
    ("i", ("lending rate",), (), "Lending rate"),
    (None, ("tipo de cambio real",), (), "Tipo de cambio real: la aplicación usa q en desviación log"),
    ("S", ("tipo de cambio",), (), "Tipo de cambio nominal (moneda local por USD)"),
    ("S", ("exchange rate",), ("real",), "Exchange rate"),
    ("u", ("desemple",), (), "Tasa de desempleo"),
    ("u", ("desocupa",), (), "Tasa de desocupación"),
    ("u", ("unemploy",), (), "Unemployment rate"),
    ("L", ("ocupad",), (), "Población ocupada"),
    ("L", ("employ",), ("unemploy",), "Employment"),
    ("K", ("stock de capital",), (), "Stock de capital"),
    (None, ("terminos de intercambio",), (), "Términos de intercambio: la aplicación usa ln TT en "
                                              "desviación log; prepáralo aparte"),
]


@dataclass
class ColumnProposal:
    index: int
    name: str
    target: str | None
    reason: str
    confidence: str = "media"                # alta | media | baja
    scale: float = 1.0
    transform: str | None = None
    unit: str = "nivel"                      # nivel | porcentaje | variación | índice
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _match(name: str) -> tuple[str | None, str] | None:
    n = norm(name)
    for target, must, must_not, why in RULES:
        if all(m in n for m in must) and not any(x in n for x in must_not):
            return target, why
    return None


def _median_abs(v: list[float | None]) -> float | None:
    x = [abs(a) for a in v if a is not None]
    return statistics.median(x) if x else None


def propose(table: Table, periods: PeriodResult | None = None) -> dict:
    """Propuesta de correspondencia: {'periods', 'context', 'columns': [ColumnProposal…]}."""
    periods = periods or interpret(table.labels)
    ctx = table_context(table)
    out, taken = [], {}
    for j, name in enumerate(table.columns):
        hit = _match(name)
        n = norm(name)
        if hit is None:
            out.append(ColumnProposal(j, name, None, "Sin correspondencia con las columnas de la "
                                                     "aplicación", confidence="baja"))
            continue
        target, why = hit
        p = ColumnProposal(j, name, target, why, confidence="alta" if target else "media")
        med = _median_abs(table.values[j])
        col_pct = "%" in name or "porcentaje" in n or "tasa" in n
        # una columna que se declara tasa («(%)», «variación», «inflación»…) no es un índice,
        # aunque el título de la tabla diga «Índice de precios» (error 64)
        col_rate = col_pct or bool(re.search(r"variacion|interanual|inflacion|crecimiento|"
                                             r"growth|inflation|change", n))
        is_index = not col_rate and (ctx["index"] or "indice" in n or n.startswith("ipc")
                                     or "index" in n)
        if target is not None and target in LEVEL_COLUMNS and ctx["growth"] and target != "S":
            p.warnings.append("La tabla da variaciones (%), no niveles: no sirve para "
                              f"{target}. Busca el cuadro en niveles (p. ej. a precios constantes, "
                              "en bolivianos)")
            p.target, p.confidence, p.unit = None, "baja", "variación"
        elif target == "pi" and is_index and not ctx["growth"]:
            p.transform, p.unit = "yoy", "índice"
            p.reason += ": índice → variación interanual"
        elif target == "pi" and ctx["cumulative"]:
            p.warnings.append("Variación acumulada en el año: no es la inflación interanual de "
                              "cada periodo")
            p.confidence = "baja"
        if p.target in FRACTION_COLUMNS and p.transform is None:
            if ctx["percent"] or ctx["growth"] or col_pct or (med is not None and med > 1.0):
                p.scale, p.unit = 0.01, "porcentaje"
        if p.target in ("Y", "C", "G", "I", "Itot", "X", "IM"):
            if ctx["nominal"]:
                p.warnings.append("A precios corrientes: el modelo usa volúmenes (precios "
                                  "constantes). Úsala solo si no hay otra")
                p.confidence = "baja"
            elif not ctx["real"]:
                p.warnings.append("El título no dice si los valores son a precios constantes: "
                                  "compruébalo")
                p.confidence = "media"
            if ctx["magnitude"]:
                p.unit = f"nivel (en {ctx['magnitude']})"
        if p.target and p.target in taken:
            p.warnings.append(f"{p.target} ya corresponde a «{table.columns[taken[p.target]]}»")
            p.target, p.confidence = None, "baja"
        if p.target:
            taken[p.target] = j
        out.append(p)
    return {"periods": periods.summary(), "context": ctx,
            "columns": [c.as_dict() for c in out]}


# --------------------------------------------------------------------------- construcción del CSV

def _fmt(v: float | None) -> str:
    return "" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.10g}"


def _check_mapping(table: Table, mapping: list[dict]) -> list[dict]:
    if not isinstance(mapping, list):
        raise MappingError("La correspondencia no es válida")
    used, out = {}, []
    for m in mapping:
        if not isinstance(m, dict):
            raise MappingError("La correspondencia no es válida")
        target = m.get("target")
        if not target:
            continue
        idx = m.get("index")
        if not isinstance(idx, int) or not 0 <= idx < len(table.columns):
            raise MappingError(f"Columna de origen no válida: {idx!r}")
        if target not in KNOWN_COLUMNS:
            raise MappingError(f"Columna de destino desconocida: {target!r}")
        if target in used:
            raise MappingError(f"Dos columnas de origen para {target}: «{table.columns[used[target]]}» "
                               f"y «{table.columns[idx]}»")
        used[target] = idx
        try:
            scale = float(m.get("scale", 1.0))
        except (TypeError, ValueError):
            raise MappingError(f"Escala no válida para {target}") from None
        if not math.isfinite(scale) or scale == 0 or abs(scale) > 1e9:
            raise MappingError(f"Escala no válida para {target}")
        tr = m.get("transform") or None
        if tr not in TRANSFORMS:
            raise MappingError(f"Transformación no válida para {target}: {tr!r}")
        out.append({"index": idx, "target": target, "scale": scale, "transform": tr})
    if not out:
        raise MappingError("No has elegido ninguna columna para importar")
    return out


def build_csv(table: Table, mapping: list[dict], *, flows: str = "sum",
              source_label: str = "", header: dict | None = None) -> tuple[str, dict]:
    """Aplica la correspondencia y devuelve (CSV de la aplicación, informe).

    El CSV lleva `periodo` y las columnas elegidas, con las escalas y transformaciones aplicadas,
    en orden creciente; una tabla mensual sale ya agregada a trimestral (D-33)."""
    maps = _check_mapping(table, mapping)
    pr = interpret(table.labels)
    rows = [(p, i) for i, p in enumerate(pr.periods) if p]
    # datos diarios o semanales: media de cada mes
    series = {}
    for m in maps:
        vals = {}
        for p, i in rows:
            v = table.values[m["index"]][i]
            vals.setdefault(p, []).append(v)
        series[m["target"]] = {p: (None if any(x is None for x in xs) else sum(xs) / len(xs))
                               for p, xs in vals.items()}
    periods = sorted(series[maps[0]["target"]])
    per_year = {"anual": 1, "trimestral": 4, "mensual": 12}[pr.frequency]
    out_cols = {}
    notes = []
    for m in maps:
        s = series[m["target"]]
        x = [s.get(p) for p in periods]
        if m["transform"]:
            k = per_year if m["transform"] == "yoy" else 1
            y = [None] * len(x)
            for t in range(k, len(x)):
                a, b = x[t], x[t - k]
                y[t] = (a / b - 1.0) if a is not None and b not in (None, 0) else None
            x = y
            notes.append(f"{m['target']}: {TRANSFORM_LABEL[m['transform']]}")
        else:
            x = [None if v is None else v * m["scale"] for v in x]
        out_cols[m["target"]] = x
    # quita filas vacías al principio (p. ej. el primer año de una variación interanual)
    first = next((t for t in range(len(periods)) if any(out_cols[c][t] is not None for c in out_cols)),
                 None)
    if first is None:
        raise MappingError("Las columnas elegidas no tienen ningún dato")
    periods = periods[first:]
    out_cols = {c: v[first:] for c, v in out_cols.items()}
    head = [f"# importado_de: {source_label}".rstrip()] if source_label else []
    desc = "; ".join(f"{m['target']} ← «{table.columns[m['index']]}»"
                     + (f" × {m['scale']:g}" if m["scale"] != 1 and not m["transform"] else "")
                     + (f" ({TRANSFORM_LABEL[m['transform']]})" if m["transform"] else "")
                     for m in maps)
    head.append(f"# columnas_importadas: {desc}")
    if pr.marks:
        marked = sorted(p for p in pr.marks if p in periods or p[:4] in {q[:4] for q in periods})
        if marked:
            head.append(f"# marcas_de_origen: {marked[0]}–{marked[-1]} "
                        f"«{next(iter(pr.marks.values()))}» (preliminar o estimado en la fuente)")
    for k, v in (header or {}).items():
        v = re.sub(r"[\r\n]+", " ", str(v)).strip()[:600]
        if v:
            head.append(f"# {k}: {v}")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["periodo"] + list(out_cols))
    for t, p in enumerate(periods):
        w.writerow([p] + [_fmt(out_cols[c][t]) for c in out_cols])
    text = "\n".join(head) + "\n" + buf.getvalue()
    report = {"frequency": pr.frequency, "n": len(periods), "first": periods[0], "last": periods[-1],
              "columns": {m["target"]: table.columns[m["index"]] for m in maps},
              "transforms": notes, "daily": pr.daily, "nested": pr.nested,
              "dropped": pr.dropped[:12], "n_dropped": len(pr.dropped), "aggregation": None}
    if pr.frequency == "mensual":
        text, summ = monthly.aggregate(text, flows)
        report["aggregation"] = {"summary": summ, "text": monthly.summary_text(summ)}
        report["frequency"] = "trimestral"
        report["n"], report["first"], report["last"] = summ["quarters"], summ["first"], summ["last"]
    return text, report
