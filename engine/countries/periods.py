"""Interpretación de las etiquetas de periodo del importador (D-35, etapa 16.2).

Convierte las etiquetas tal como vienen en las tablas de los institutos (`tabular.Table.labels`)
en periodos de la aplicación: «1995» (anual), «1995Q1» (trimestral) o «1995-01» (mensual).

Reconoce:
  - años: 1995, "1995", "2019(p)", "2019 (p)", "2019p", "2019*";
  - trimestres: 2024Q1, 2024-Q1, 2024T1, "2024 T1", "T1 2024", "1T2024", "I Trim. 2024",
    "I Trimestre 2024", "Trim. I 2024", "1er trimestre 2024", "Primer trimestre de 2024";
  - meses: 2024-01, 2024/01, 2024M01, 01/2024, 01-2024, "ene-24", "Ene. 2024", "enero 2024",
    "Enero de 2024", "2024 enero" (también en inglés: jan, apr, aug, dec);
  - fechas (de Excel o ISO 2024-01-31): mes; si hay varias en un mismo mes son datos diarios o
    semanales y se promedian por mes (`daily`);
  - formato anidado: una fila con el año (a menudo el total anual) seguida de sus trimestres o
    meses sin año (« I   Trimestre», "Enero"): el año se toma de la fila anterior y las filas
    de año se descartan (`dropped`).
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field

MONTHS = {"ene": 1, "jan": 1, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "may": 5, "jun": 6, "jul": 7,
          "ago": 8, "aug": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12, "dec": 12}
ORDINAL = {"primer": 1, "primero": 1, "1er": 1, "1ro": 1, "segundo": 2, "2do": 2, "tercer": 3,
           "tercero": 3, "3er": 3, "3ro": 3, "cuarto": 4, "4to": 4}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4}


class PeriodError(ValueError):
    """Error explicable (mensaje en español) al interpretar los periodos."""


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _year(y: str) -> int:
    y = int(y)
    if y < 100:                                          # «ene-24»: siglo por cercanía
        pivot = (dt.date.today().year + 5) % 100
        y += 2000 if y <= pivot else 1900
    return y


@dataclass
class Parsed:
    kind: str                     # year | quarter | month | date | none
    year: int | None = None
    sub: int | None = None        # trimestre (1–4) o mes (1–12)
    mark: str = ""                # «(p)», «*»… (preliminar, estimado)
    day: int | None = None


_MARK = r"\s*(\(\s*[a-z]{1,3}\s*\)|[per]\b|\*+)?"
_RE_YEAR = re.compile(r"^((?:1[89]|20|21)\d\d)" + _MARK + r"\s*$")
_RE_Q = [
    (re.compile(r"^((?:19|20)\d\d)\s*[-/ ]?\s*[qt]\s*([1-4])" + _MARK + r"$"), "yq"),
    (re.compile(r"^[qt]\s*([1-4])\s*[-/ ]?\s*((?:19|20)\d\d)" + _MARK + r"$"), "qy"),
    (re.compile(r"^([1-4])\s*[qt]\s*[-/ ]?\s*((?:19|20)\d\d)" + _MARK + r"$"), "qy"),
    (re.compile(r"^(iv|i{1,3})\s*(?:trim\w*\.?|t\.?|q)\s*(?:de\s+)?((?:19|20)\d\d)" + _MARK + r"$"), "ry"),
    (re.compile(r"^trim\w*\.?\s*(i{1,3}|iv|[1-4])\s*(?:de\s+)?((?:19|20)\d\d)" + _MARK + r"$"), "ry"),
    (re.compile(r"^(" + "|".join(ORDINAL) + r")\s*trim\w*\.?\s*(?:de\s+|del\s+)?((?:19|20)\d\d)" + _MARK + r"$"),
     "oy"),
    (re.compile(r"^((?:19|20)\d\d)\s*[-/ ]?\s*(iv|i{1,3})\s*(?:trim\w*\.?)?" + _MARK + r"$"), "yr"),
]
_RE_Q_NOYEAR = [
    (re.compile(r"^(iv|i{1,3})\s*(?:trim\w*\.?|t\.?|q)$"), "r"),
    (re.compile(r"^trim\w*\.?\s*(i{1,3}|iv|[1-4])$"), "r"),
    (re.compile(r"^[qt]\s*([1-4])$"), "n"),
    (re.compile(r"^([1-4])\s*[qt]$"), "n"),
    (re.compile(r"^(" + "|".join(ORDINAL) + r")\s*trim\w*\.?$"), "o"),
]
_MON = r"(" + "|".join(MONTHS) + r")[a-z]*\.?"
_RE_M = [
    (re.compile(r"^((?:19|20)\d\d)\s*[-/m]\s*(\d{1,2})" + _MARK + r"$"), "ym"),
    (re.compile(r"^(\d{1,2})\s*[-/]\s*((?:19|20)\d\d)" + _MARK + r"$"), "my"),
    (re.compile(r"^" + _MON + r"\s*[-/ ]?\s*(?:de\s+|del\s+)?(\d{2}|(?:19|20)\d\d)" + _MARK + r"$"), "Ny"),
    (re.compile(r"^((?:19|20)\d\d)\s*[-/ ]?\s*" + _MON + _MARK + r"$"), "yN"),
]
_RE_M_NOYEAR = re.compile(r"^" + _MON + r"$")
_RE_DATE = re.compile(r"^((?:19|20)\d\d)-(\d{2})-(\d{2})(?:[ t].*)?$")


def _mark(m: re.Match, idx: int) -> str:
    g = m.group(idx) if m.lastindex and m.lastindex >= idx else None
    return (g or "").strip()


def parse_label(label) -> Parsed:
    """Una etiqueta → Parsed (kind = none si no se reconoce)."""
    if isinstance(label, (dt.datetime, dt.date)):
        return Parsed("date", label.year, label.month, day=label.day)
    if isinstance(label, (int, float)) and not isinstance(label, bool):
        if float(label).is_integer() and 1800 <= label <= 2200:
            return Parsed("year", int(label))
        return Parsed("none")
    s = _norm(label)
    if not s:
        return Parsed("none")
    m = _RE_DATE.match(s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return Parsed("date", y, mo, day=d)
    m = _RE_YEAR.match(s)
    if m:
        return Parsed("year", int(m.group(1)), mark=_mark(m, 2))
    for rx, kind in _RE_Q:
        m = rx.match(s)
        if m:
            a, b = m.group(1), m.group(2)
            if kind == "yq":
                y, q = int(a), int(b)
            elif kind == "qy":
                y, q = int(b), int(a)
            elif kind == "ry":
                y, q = int(b), (ROMAN.get(a) or int(a))
            elif kind == "oy":
                y, q = int(b), ORDINAL[a]
            else:                                         # yr
                y, q = int(a), ROMAN[b]
            return Parsed("quarter", y, q, mark=_mark(m, 3))
    for rx, kind in _RE_M:
        m = rx.match(s)
        if m:
            a, b = m.group(1), m.group(2)
            if kind == "ym":
                y, mo = int(a), int(b)
            elif kind == "my":
                y, mo = int(b), int(a)
            elif kind == "Ny":
                y, mo = _year(b), MONTHS[a]
            else:                                         # yN
                y, mo = int(a), MONTHS[b]
            if 1 <= mo <= 12:
                return Parsed("month", y, mo, mark=_mark(m, 3))
    for rx, kind in _RE_Q_NOYEAR:
        m = rx.match(s)
        if m:
            a = m.group(1)
            q = ROMAN.get(a) or ORDINAL.get(a) or int(a)
            return Parsed("quarter", None, q)
    m = _RE_M_NOYEAR.match(s)
    if m:
        return Parsed("month", None, MONTHS[m.group(1)])
    return Parsed("none")


@dataclass
class PeriodResult:
    """Periodos interpretados, fila a fila (None = la fila se descarta)."""
    frequency: str                             # anual | trimestral | mensual
    periods: list[str | None]                  # mismo largo que las etiquetas
    dropped: list[str] = field(default_factory=list)          # etiquetas descartadas (totales anuales)
    marks: dict = field(default_factory=dict)  # periodo → marca («(p)»)
    nested: bool = False
    daily: bool = False                        # varias fechas en un mes → media mensual
    descending: bool = False

    def summary(self) -> dict:
        kept = [p for p in self.periods if p]
        return {"frequency": self.frequency, "n": len(kept), "first": min(kept) if kept else None,
                "last": max(kept) if kept else None, "nested": self.nested,
                "dropped": self.dropped[:12], "n_dropped": len(self.dropped),
                "marks": dict(list(self.marks.items())[:12]), "daily": self.daily,
                "descending": self.descending}


def _label_text(label) -> str:
    if isinstance(label, (dt.datetime, dt.date)):
        return label.strftime("%Y-%m-%d")
    return str(label).strip()


def interpret(labels: list) -> PeriodResult:
    """Etiquetas → PeriodResult. Lanza PeriodError si no se pueden interpretar."""
    parsed = [parse_label(x) for x in labels]
    bad = [_label_text(labels[i]) for i, p in enumerate(parsed) if p.kind == "none"]
    if bad:
        raise PeriodError("Periodos que no se reconocen: " + ", ".join(bad[:5])
                          + (" …" if len(bad) > 5 else "")
                          + ". Formatos: 2024, 2024Q1, «I Trimestre 2024», 2024-01, «ene-24», "
                            "«Enero 2024» o una fecha.")
    kinds = {p.kind for p in parsed}
    sub = kinds & {"quarter", "month", "date"}
    if len(sub) > 1:
        raise PeriodError("La tabla mezcla trimestres y meses: sube una frecuencia por fichero.")
    nested = "year" in kinds and bool(sub)
    no_year = any(p.year is None for p in parsed)
    if no_year and not nested:
        raise PeriodError("Hay trimestres o meses sin año y ninguna fila con el año encima.")
    periods: list[str | None] = []
    dropped, marks = [], {}
    cur_year = None
    if not sub:                                        # anual
        freq = "anual"
        for lab, p in zip(labels, parsed):
            periods.append(str(p.year))
            if p.mark:
                marks[str(p.year)] = p.mark
    else:
        kind = sub.pop()
        freq = "trimestral" if kind == "quarter" else "mensual"
        for lab, p in zip(labels, parsed):
            if p.kind == "year":
                cur_year = p.year
                dropped.append(_label_text(lab))
                periods.append(None)
                if p.mark:
                    marks[str(p.year)] = p.mark
                continue
            y = p.year if p.year is not None else cur_year
            if y is None:
                raise PeriodError(f"No se sabe a qué año pertenece «{_label_text(lab)}».")
            per = f"{y}Q{p.sub}" if kind == "quarter" else f"{y}-{p.sub:02d}"
            periods.append(per)
            if p.mark:
                marks[per] = p.mark
        if nested:                                     # la marca del año vale para sus subperiodos
            for per in [x for x in periods if x]:
                y = per[:4]
                if y in marks and per not in marks:
                    marks[per] = marks[y]
            marks = {k: v for k, v in marks.items() if len(k) > 4}
    kept = [p for p in periods if p]
    daily = False
    if len(set(kept)) != len(kept):
        dup_dates = all(p.kind == "date" for p in parsed if p.kind != "year")
        if not dup_dates:
            dups = sorted({p for p in kept if kept.count(p) > 1})
            raise PeriodError("Periodos repetidos: " + ", ".join(dups[:5]))
        daily = True
    order = [p for i, p in enumerate(kept) if i == 0 or p != kept[i - 1]]
    descending = len(order) > 1 and order == sorted(order, reverse=True)
    if not descending and order != sorted(order):
        raise PeriodError("Los periodos no están en orden (ni creciente ni decreciente).")
    return PeriodResult(freq, periods, dropped, marks, nested, daily, descending)
