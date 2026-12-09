"""Lector general de tablas para el importador de datos (D-35, etapa 16.1).

Lee lo que publican los institutos de estadística y los bancos centrales tal como viene:
  - CSV/TXT: codificación (UTF-8 o Windows-1252/Latin-1), separador (, ; tabulador |),
    números con coma decimal, separador de miles, % y signo menos tipográfico;
  - .xlsx (openpyxl, solo valores: las fórmulas no se ejecutan) y .xls (xlrd);
  - varias hojas (se elige una);
  - títulos y notas alrededor del bloque de datos;
  - periodos en filas o en columnas (se traspone).

Devuelve una `Table`: etiquetas de periodo tal como vienen (texto), nombres de columna y valores
numéricos (None si la celda está vacía o no es un número). Interpretar los periodos (años,
trimestres anidados bajo su año, meses en español…) es cosa de la etapa 16.2.

Seguridad: el fichero es dato no confiable. Se lee en memoria, con límites de tamaño, filas y
columnas; nunca se escribe en disco ni se ejecuta nada de él.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import math
import re
import zipfile
from dataclasses import dataclass, field

MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 20000
MAX_COLS = 400
MAX_SHEETS = 60


class TableError(ValueError):
    """Error explicable (mensaje en español) al leer un fichero de datos."""


# --------------------------------------------------------------------------- números

_NUM_CHARS = re.compile(r"^[+\-−–]?[\d.,'’\s ]*\d[\d.,'’\s ]*%?$")
NA_TEXT = {"", "-", "–", "—", "..", "...", "…", "na", "n.a.", "n/a", "nd", "n.d.", "s.d.", "s/d",
           "nan", "null", "x", "(x)", "(p)"}


def parse_number(text, decimal: str = ".") -> float | None:
    """Número escrito como texto → float (None si no lo es).

    `decimal` es el separador decimal del fichero ("." o ","). Admite separador de miles
    (punto, coma, espacio, apóstrofo), % (se devuelve el número tal cual: la conversión a
    fracción la decide el usuario en 16.2), paréntesis contables y el signo menos tipográfico."""
    if text is None:
        return None
    if isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        f = float(text)
        return f if math.isfinite(f) else None
    s = str(text).strip().replace(" ", " ").replace(" ", " ")
    if s.lower() in NA_TEXT:
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1].strip()
    s = s.rstrip("%").strip()
    if not _NUM_CHARS.match(s):
        return None
    s = s.replace("−", "-").replace("–", "-")
    s = re.sub(r"[\s'’]", "", s)
    if decimal == ",":
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        f = float(s)
    except ValueError:
        return None
    if not math.isfinite(f):
        return None
    return -f if neg else f


# --------------------------------------------------------------------------- periodos (aprox.)

_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "set", "oct", "nov", "dic",
           "jan", "apr", "aug", "dec")
_YEAR_IN_TEXT = re.compile(r"(?<!\d)(1[89]\d\d|20\d\d|21\d\d)(?!\d)")
_QUARTER_WORD = re.compile(r"(?i)\b(trim|trimestre|quarter|[1-4]\s*[tq]\b|[tq]\s*[1-4]\b|"
                           r"(i{1,3}|iv)\s*(trim|t\b|q\b))")
_MONTH_WORD = re.compile(r"(?i)\b(" + "|".join(_MONTHS) + r")[a-záéíóú]*\.?\b")


def looks_like_period(v) -> bool:
    """¿Parece una etiqueta de periodo? (aproximación para encontrar la tabla; 16.2 la interpreta)."""
    if isinstance(v, (dt.date, dt.datetime)):
        return True
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, (int, float)):
        return float(v).is_integer() and 1800 <= v <= 2200
    s = str(v).strip()
    if not s or len(s) > 40:
        return False
    if _YEAR_IN_TEXT.search(s) and len(re.sub(r"\D", "", s)) <= 8:
        return True
    return bool(_QUARTER_WORD.search(s) or _MONTH_WORD.search(s))


# --------------------------------------------------------------------------- lectura de rejillas

@dataclass
class Grid:
    """Celdas de una hoja (texto, número, fecha o None) y lo que se supo al leerla."""
    rows: list[list]
    format: str                       # csv | xlsx | xls
    sheets: list[str]
    sheet: str | None
    encoding: str | None = None
    separator: str | None = None
    decimal: str = "."


def _limit_rows(rows: list[list]) -> list[list]:
    if len(rows) > MAX_ROWS:
        raise TableError(f"El fichero tiene más de {MAX_ROWS} filas")
    width = max((len(r) for r in rows), default=0)
    if width > MAX_COLS:
        raise TableError(f"El fichero tiene más de {MAX_COLS} columnas")
    # quita las columnas y filas vacías del final
    while rows and all(c is None or (isinstance(c, str) and not c.strip()) for c in rows[-1]):
        rows.pop()
    return [list(r) + [None] * (width - len(r)) for r in rows]


def _decode(data: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc), ("utf-8" if enc == "utf-8-sig" else enc)
        except UnicodeDecodeError:
            continue
    raise TableError("No se reconoce la codificación del texto")


def _sniff_separator(lines: list[str]) -> str:
    """El separador que da el mismo número (>1) de campos en más líneas."""
    best, score = ",", -1
    sample = [ln for ln in lines if ln.strip()][:200]
    for sep in (";", "\t", ",", "|"):
        counts = [len(next(csv.reader([ln], delimiter=sep))) for ln in sample]
        counts = [c for c in counts if c > 1]
        if not counts:
            continue
        mode = max(set(counts), key=counts.count)
        s = counts.count(mode) * (1 + (sep != ","))      # empate → preferir ; o tabulador
        if s > score:
            best, score = sep, s
    return best


def _sniff_decimal(cells: list[str], sep: str) -> str:
    """¿Coma o punto decimal? Se mira cómo aparecen en las celdas numéricas."""
    comma = point = 0
    for c in cells:
        c = c.strip()
        if re.fullmatch(r"[+\-−]?\d{1,3}(\.\d{3})+(,\d+)?%?", c) or re.fullmatch(r"[+\-−]?\d+,\d+%?", c):
            comma += 1
        elif re.fullmatch(r"[+\-−]?\d{1,3}(,\d{3})+(\.\d+)?%?", c) or re.fullmatch(r"[+\-−]?\d+\.\d+%?", c):
            point += 1
    if comma > point:
        return ","
    if point > comma:
        return "."
    return "," if sep in (";", "\t") else "."


def _read_csv(data: bytes) -> Grid:
    text, enc = _decode(data)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sep = _sniff_separator(lines)
    raw = list(csv.reader(lines, delimiter=sep))
    dec = _sniff_decimal([c for r in raw for c in r], sep)
    rows = []
    for r in raw:
        row = []
        for c in r:
            c = c.strip()
            n = parse_number(c, dec)
            row.append(None if c == "" else (n if n is not None else c))
        rows.append(row)
    return Grid(_limit_rows(rows), "csv", [], None, enc, sep, dec)


def _read_xlsx(data: bytes, sheet: str | None) -> Grid:
    import openpyxl
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError, ValueError) as exc:
        raise TableError(f"No se pudo abrir el Excel (.xlsx): {exc}") from None
    try:
        names = wb.sheetnames[:MAX_SHEETS]
        name = _choose_sheet(names, sheet)
        ws = wb[name]
        rows = []
        for r in ws.iter_rows(values_only=True):
            if len(rows) >= MAX_ROWS + 1:
                break
            rows.append(list(r[:MAX_COLS + 1]))
    finally:
        wb.close()
    return Grid(_limit_rows(rows), "xlsx", names, name)


def _read_xls(data: bytes, sheet: str | None) -> Grid:
    import xlrd
    try:
        wb = xlrd.open_workbook(file_contents=data, on_demand=True)
    except Exception as exc:                          # xlrd lanza tipos propios variados
        raise TableError(f"No se pudo abrir el Excel antiguo (.xls): {exc}") from None
    try:
        names = wb.sheet_names()[:MAX_SHEETS]
        name = _choose_sheet(names, sheet)
        ws = wb.sheet_by_name(name)
        if ws.nrows > MAX_ROWS + 1:
            raise TableError(f"El fichero tiene más de {MAX_ROWS} filas")
        rows = []
        for i in range(ws.nrows):
            row = []
            for j in range(min(ws.ncols, MAX_COLS + 1)):
                cell = ws.cell(i, j)
                if cell.ctype == xlrd.XL_CELL_DATE:
                    try:
                        row.append(xlrd.xldate.xldate_as_datetime(cell.value, wb.datemode))
                    except (ValueError, OverflowError):
                        row.append(cell.value)
                elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                    row.append(None)
                elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                    row.append(None)
                else:
                    row.append(cell.value)
            rows.append(row)
    finally:
        wb.release_resources()
    return Grid(_limit_rows(rows), "xls", names, name)


def _choose_sheet(names: list[str], sheet: str | None) -> str:
    if not names:
        raise TableError("El libro no tiene hojas")
    if sheet is None:
        return names[0]
    if sheet not in names:
        raise TableError(f"No existe la hoja {sheet!r}")
    return sheet


def read_grid(data: bytes, filename: str, sheet: str | None = None) -> Grid:
    """Bytes de un fichero → rejilla de celdas de una hoja (la primera si no se elige)."""
    if not isinstance(data, (bytes, bytearray)):
        raise TableError("El contenido del fichero no es válido")
    if len(data) > MAX_BYTES:
        raise TableError(f"El fichero supera {MAX_BYTES // 1048576} MiB")
    if not data:
        raise TableError("El fichero está vacío")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if data[:4] == b"PK\x03\x04":                        # zip: xlsx (aunque se llame .xls)
        return _read_xlsx(bytes(data), sheet)
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":   # OLE2: xls antiguo
        return _read_xls(bytes(data), sheet)
    if ext in ("xlsx", "xlsm", "xls", "ods"):
        if ext == "ods":
            raise TableError("Formato .ods no admitido: guárdalo como .xlsx o .csv")
        raise TableError("El fichero no parece un Excel válido")
    if b"\x00" in data[:4096]:
        raise TableError("El fichero no es texto ni Excel")
    return _read_csv(bytes(data))


# --------------------------------------------------------------------------- bloque de datos

@dataclass
class Table:
    """Tabla con los periodos en filas, lista para interpretar (16.2)."""
    labels: list[str]                    # etiquetas de periodo tal como vienen
    columns: list[str]                   # nombres de las series
    values: list[list[float | None]]     # values[j][i]: serie j, periodo i
    title: list[str] = field(default_factory=list)       # líneas de texto antes de la tabla
    notes: list[str] = field(default_factory=list)       # líneas de texto después
    orientation: str = "rows"            # rows | columns (si venían en columnas, se traspuso)
    format: str = "csv"
    sheets: list[str] = field(default_factory=list)
    sheet: str | None = None
    encoding: str | None = None
    separator: str | None = None
    decimal: str = "."
    text_cells: dict = field(default_factory=dict)       # columna → nº de celdas con texto
    skipped_rows: list[str] = field(default_factory=list)  # filas dentro del bloque sin datos

    def summary(self, sample: int = 3) -> dict:
        """Resumen JSON para la API y el asistente."""
        cols = []
        for j, name in enumerate(self.columns):
            v = self.values[j]
            nums = [x for x in v if x is not None]
            cols.append({"index": j, "name": name, "n": len(nums),
                         "first": next((self.labels[i] for i, x in enumerate(v) if x is not None), None),
                         "last": next((self.labels[i] for i in range(len(v) - 1, -1, -1)
                                       if v[i] is not None), None),
                         "sample": nums[:sample], "min": min(nums) if nums else None,
                         "max": max(nums) if nums else None,
                         "text_cells": self.text_cells.get(name, 0)})
        return {"format": self.format, "sheets": self.sheets, "sheet": self.sheet,
                "encoding": self.encoding, "separator": self.separator, "decimal": self.decimal,
                "orientation": self.orientation, "title": self.title, "notes": self.notes,
                "n_periods": len(self.labels), "labels_head": self.labels[:8],
                "labels_tail": self.labels[-4:], "columns": cols,
                "skipped_rows": self.skipped_rows[:20]}


def _is_empty(c) -> bool:
    return c is None or (isinstance(c, str) and not c.strip())


def _is_num(c, dec: str) -> bool:
    return parse_number(c, dec) is not None if not isinstance(c, (dt.date, dt.datetime)) else False


def _text(c) -> str:
    if c is None:
        return ""
    if isinstance(c, dt.datetime):
        return c.strftime("%Y-%m-%d") if (c.hour, c.minute, c.second) == (0, 0, 0) else c.isoformat()
    if isinstance(c, dt.date):
        return c.isoformat()
    if isinstance(c, float) and c.is_integer():
        return str(int(c))
    return re.sub(r"\s+", " ", str(c)).strip()


def _label_column(rows: list[list], dec: str) -> int | None:
    """La columna con más etiquetas de periodo (las de la izquierda ganan los empates)."""
    best, score = None, 0
    width = len(rows[0]) if rows else 0
    for j in range(min(width, 6)):
        col = [r[j] for r in rows if not _is_empty(r[j])]
        n = sum(looks_like_period(c) for c in col)
        if n >= 2 and n > score:
            best, score = j, n
    return best


def _header_periods(rows: list[list], dec: str) -> tuple[int, int] | None:
    """Fila (y nº de celdas) con más etiquetas de periodo seguidas: periodos en columnas."""
    best = None
    for i, r in enumerate(rows[:60]):
        n = sum(looks_like_period(c) for c in r[1:])
        if n >= 3 and (best is None or n > best[1]):
            best = (i, n)
    return best


def _transpose(rows: list[list]) -> list[list]:
    width = max((len(r) for r in rows), default=0)
    return [[r[j] if j < len(r) else None for r in rows] for j in range(width)]


def extract_table(grid: Grid) -> Table:
    """Localiza el bloque de datos de una rejilla y lo devuelve con los periodos en filas."""
    rows = grid.rows
    if not rows:
        raise TableError("La hoja está vacía")
    dec = grid.decimal
    orientation = "rows"
    lab = _label_column(rows, dec)
    hdr = _header_periods(rows, dec)
    n_lab = 0 if lab is None else sum(looks_like_period(r[lab]) for r in rows)
    if hdr and hdr[1] > n_lab:
        # periodos en una fila: se traspone y los títulos de arriba pasan a ser texto previo
        title_rows = [r for r in rows[:hdr[0]] if all(_is_empty(c) for c in r[1:])]
        body = rows[hdr[0]:]
        rows = _transpose(body)
        orientation = "columns"
        lab = 0
        pre_title = [_text(r[0]) for r in title_rows if not _is_empty(r[0])]
    else:
        pre_title = []
        if lab is None:
            raise TableError("No se encuentra ninguna columna con periodos (años, trimestres o "
                             "meses)")

    width = len(rows[0])
    data_cols = [j for j in range(width) if j != lab]

    def is_data_row(r) -> bool:
        return looks_like_period(r[lab]) and any(_is_num(r[j], dec) for j in data_cols)

    data_idx = [i for i, r in enumerate(rows) if is_data_row(r)]
    if len(data_idx) < 2:
        raise TableError("No se encuentran al menos dos periodos con datos")
    first, last = data_idx[0], data_idx[-1]
    # cabecera: la última fila antes de los datos con texto en las columnas de datos
    header_i = None
    for i in range(first - 1, -1, -1):
        r = rows[i]
        if sum(not _is_empty(r[j]) and not _is_num(r[j], dec) for j in data_cols) >= 1:
            header_i = i
            break
    used = [j for j in data_cols if any(not _is_empty(rows[i][j]) for i in range(first, last + 1))]
    names, seen = [], {}
    for j in used:
        base = _text(rows[header_i][j]) if header_i is not None else ""
        # cabeceras en varias filas (p. ej. «Tasa» / «activa»): se juntan las de encima
        if header_i is not None:
            k = header_i - 1
            while k >= 0 and k >= header_i - 2 and not _is_empty(rows[k][j]) \
                    and not _is_num(rows[k][j], dec) and sum(not _is_empty(c) for c in rows[k]) > 1:
                base = f"{_text(rows[k][j])} {base}".strip()
                k -= 1
        base = base or f"Columna {j + 1}"
        if base in seen:
            seen[base] += 1
            base = f"{base} ({seen[base]})"
        else:
            seen[base] = 1
        names.append(base)
    labels, values = [], [[] for _ in used]
    text_cells = {}
    skipped = []
    for i in range(first, last + 1):
        r = rows[i]
        if _is_empty(r[lab]) and all(_is_empty(r[j]) for j in used):
            continue
        if not looks_like_period(r[lab]):
            if any(not _is_empty(r[j]) for j in used) or not _is_empty(r[lab]):
                skipped.append(_text(r[lab]) or f"fila {i + 1}")
            continue
        labels.append(_text(r[lab]))
        for k, j in enumerate(used):
            v = parse_number(r[j], dec) if not isinstance(r[j], (dt.date, dt.datetime)) else None
            values[k].append(v)
            if v is None and not _is_empty(r[j]):
                text_cells[names[k]] = text_cells.get(names[k], 0) + 1
    title_end = header_i if header_i is not None else first
    title = pre_title + [" ".join(_text(c) for c in r if not _is_empty(c))
                         for r in rows[:title_end] if any(not _is_empty(c) for c in r)]
    notes = [" ".join(_text(c) for c in r if not _is_empty(c))
             for r in rows[last + 1:] if any(not _is_empty(c) for c in r)]
    if orientation == "columns":
        title = pre_title
        notes = []
    return Table(labels, names, values, title=title[:10], notes=notes[:20],
                 orientation=orientation, format=grid.format, sheets=grid.sheets,
                 sheet=grid.sheet, encoding=grid.encoding, separator=grid.separator,
                 decimal=dec, text_cells=text_cells, skipped_rows=skipped)


def read_table(data: bytes, filename: str, sheet: str | None = None) -> Table:
    """Fichero (bytes) → Table con los periodos en filas."""
    return extract_table(read_grid(data, filename, sheet))
