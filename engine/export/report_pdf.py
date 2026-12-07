"""Informe PDF y PDF de un gráfico (etapa 10), con reportlab.

- Los gráficos llegan como PNG (Plotly.toImage en el navegador); las tablas, como datos.
- Las explicaciones se leen de web/content/es (nunca del cliente) y se convierten de Markdown
  a párrafos de reportlab. Las fórmulas TeX se traducen a texto con subíndices y superíndices
  (`tex_to_markup`): reportlab no interpreta KaTeX.
- Fuentes incluidas en engine/export/fonts (Noto Sans para el texto, DejaVu Sans para fórmulas).
"""
from __future__ import annotations

import base64
import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from engine.export.common import (COMPONENT_LABEL, COMPONENT_ORDER, MODE_LABEL, RESULT_VARS,
                                  ExportError, errata_md, explanation_md, fmt_es, parity,
                                  preset_status, preset_value, scenario_results, symbols, var_info)

FONTS = Path(__file__).resolve().parent / "fonts"
_FONTS_OK = False


def _register_fonts() -> None:
    global _FONTS_OK
    if _FONTS_OK:
        return
    from reportlab.lib.fonts import addMapping
    for name, file in (("Noto", "NotoSans-Regular.ttf"), ("Noto-Bold", "NotoSans-Bold.ttf"),
                       ("Noto-Italic", "NotoSans-Italic.ttf"), ("Noto-BoldItalic", "NotoSans-BoldItalic.ttf"),
                       ("Math", "DejaVuSans.ttf"), ("Math-Bold", "DejaVuSans-Bold.ttf"),
                       ("Mono", "DejaVuSansMono.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))
    addMapping("Noto", 0, 0, "Noto")
    addMapping("Noto", 1, 0, "Noto-Bold")
    addMapping("Noto", 0, 1, "Noto-Italic")
    addMapping("Noto", 1, 1, "Noto-BoldItalic")
    addMapping("Math", 0, 0, "Math")
    addMapping("Math", 1, 0, "Math-Bold")
    addMapping("Math", 0, 1, "Math")
    addMapping("Math", 1, 1, "Math-Bold")
    _FONTS_OK = True


# --------------------------------------------------------------------------- TeX → marcado

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν",
    "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "ϕ", "varphi": "φ",
    "chi": "χ", "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}
SYMBOL = {
    "cdot": "·", "times": "×", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "neq": "≠", "ne": "≠",
    "approx": "≈", "in": "∈", "ni": "∋", "to": "→", "rightarrow": "→", "Rightarrow": "⇒",
    "leftarrow": "←", "uparrow": "↑", "downarrow": "↓", "sum": "∑", "partial": "∂", "infty": "∞",
    "dots": "…", "ldots": "…", "cdots": "⋯", "pm": "±", "mp": "∓", "lvert": "|", "rvert": "|",
    "vert": "|", "mid": "|", "prime": "′", "equiv": "≡", "propto": "∝", "sim": "∼",
    "quad": "  ", "qquad": "    ", "lbrace": "{", "rbrace": "}",
    "{": "{", "}": "}", "%": "%", "$": "$", "_": "_", "&": "&", "#": "#",
    ",": " ", ";": " ", ":": " ", "!": "", " ": " ",
}
RELATIONS = {"le", "leq", "ge", "geq", "neq", "ne", "approx", "in", "ni", "to", "rightarrow",
             "Rightarrow", "equiv", "sim", "propto"}
FUNCS = {"ln", "log", "exp", "min", "max", "lim", "sin", "cos", "det"}
DROP = {"left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr",
        "displaystyle", "textstyle", "limits", "nolimits"}
ACCENT = {"bar": "̄", "overline": "̄", "tilde": "̃", "widetilde": "̃",
          "hat": "̂", "widehat": "̂", "dot": "̇", "vec": "⃗"}
TEXTLIKE = {"text", "mathrm", "textrm", "operatorname", "mathit", "textit", "mathbf", "textbf",
            "boldsymbol", "mathsf", "mathcal"}


class _TeX:
    def __init__(self, src: str):
        self.s = src
        self.i = 0

    def peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def group(self) -> str:
        """Lee un argumento: {…}, un comando o un carácter; devuelve el marcado."""
        while self.peek() == " ":
            self.i += 1
        c = self.peek()
        if c == "{":
            self.i += 1
            out = self.seq(stop="}")
            self.i += 1
            return out
        if c == "\\":
            return self.command()
        if not c:
            return ""
        self.i += 1
        return escape(c)

    def raw_group(self) -> str:
        """Texto literal de un argumento {…} (para \\text)."""
        while self.peek() == " ":
            self.i += 1
        if self.peek() != "{":
            ch = self.peek()
            self.i += 1 if ch else 0
            return escape(ch)
        depth, start = 0, self.i
        while self.i < len(self.s):
            ch = self.s[self.i]
            depth += ch == "{"
            depth -= ch == "}"
            self.i += 1
            if depth == 0:
                break
        return escape(self.s[start + 1:self.i - 1])

    def command(self) -> str:
        self.i += 1                                   # salta "\"
        m = re.match(r"[A-Za-z]+", self.s[self.i:])
        if not m:                                     # \, \; \{ …
            ch = self.peek()
            self.i += 1
            if ch == "\\":
                return "<br/>"
            return escape(SYMBOL.get(ch, ch))
        name = m.group(0)
        self.i += len(name)
        if name in GREEK:
            return GREEK[name]
        if name in SYMBOL:
            sym = SYMBOL[name]
            return f"\u2009{escape(sym)}\u2009" if name in RELATIONS else escape(sym)
        if name in FUNCS:
            return f"{name} "
        if name in DROP:
            return ""
        if name in ("frac", "tfrac", "dfrac"):
            a, b = self.group(), self.group()
            wrap = lambda t: t if re.fullmatch(r"[\wͰ-Ͽ̀-ͯ]+", re.sub(r"<[^>]+>", "", t)) else f"({t})"
            return f"{wrap(a)}/{wrap(b)}"
        if name in ACCENT:
            arg = self.group()
            plain = re.sub(r"<[^>]+>", "", arg)
            if len(plain) == 1:
                return arg + ACCENT[name]
            return f"{arg}{ACCENT[name]}" if not arg.endswith(">") else arg
        if name in TEXTLIKE:
            return self.raw_group() if name.startswith("text") or name == "mathrm" else self.group()
        if name == "sqrt":
            return f"√({self.group()})"
        return escape(name)                           # comando desconocido: se muestra su nombre

    def seq(self, stop: str = "") -> str:
        out = []
        while self.i < len(self.s):
            c = self.peek()
            if stop and c == stop:
                break
            if c in "_^":
                self.i += 1
                arg = self.group()
                tag = "sub" if c == "_" else "super"
                out.append(f"<{tag}>{arg}</{tag}>")
            elif c == "\\":
                out.append(self.command())
            elif c == "{":
                out.append(self.group())
            elif c == "}":                            # llave suelta
                self.i += 1
            elif c == "-":
                self.i += 1
                out.append("−")
            elif c == " ":
                self.i += 1
            elif c in "=<>":
                self.i += 1
                out.append(f"\u2009{escape(c)}\u2009")
            else:
                self.i += 1
                out.append(escape(c))
        return "".join(out)


def tex_to_markup(tex: str) -> str:
    """Fórmula TeX → marcado de Paragraph de reportlab (fuente con griego y símbolos)."""
    try:
        body = _TeX(tex.strip()).seq()
    except Exception:                                 # nunca debe romper el informe
        body = escape(tex)
    return f'<font name="Math">{body}</font>'


# --------------------------------------------------------------------------- Markdown → flujo

def _styles() -> dict:
    base = ParagraphStyle("base", fontName="Noto", fontSize=9.5, leading=13.2, spaceAfter=4)
    return {
        "base": base,
        "small": ParagraphStyle("small", parent=base, fontSize=8, leading=10.5, textColor=colors.HexColor("#4a5058")),
        "cell": ParagraphStyle("cell", parent=base, fontSize=8, leading=10, spaceAfter=0),
        "cellr": ParagraphStyle("cellr", parent=base, fontSize=8, leading=10, spaceAfter=0, alignment=2),
        "cellb": ParagraphStyle("cellb", parent=base, fontName="Noto-Bold", fontSize=8, leading=10, spaceAfter=0),
        "h1": ParagraphStyle("h1", parent=base, fontName="Noto-Bold", fontSize=17, leading=21, spaceBefore=6, spaceAfter=8),
        "h2": ParagraphStyle("h2", parent=base, keepWithNext=1, fontName="Noto-Bold", fontSize=13, leading=16, spaceBefore=10, spaceAfter=5,
                             textColor=colors.HexColor("#1b4f8f")),
        "h3": ParagraphStyle("h3", parent=base, keepWithNext=1, fontName="Noto-Bold", fontSize=11, leading=14, spaceBefore=7, spaceAfter=3),
        "h4": ParagraphStyle("h4", parent=base, keepWithNext=1, fontName="Noto-Bold", fontSize=9.8, leading=13, spaceBefore=5, spaceAfter=2),
        "math": ParagraphStyle("math", parent=base, alignment=TA_CENTER, fontSize=10.5, leading=15, spaceBefore=2, spaceAfter=6),
        "quote": ParagraphStyle("quote", parent=base, leftIndent=8, borderPadding=(3, 4, 3, 6),
                                backColor=colors.HexColor("#f1f4f8"), borderColor=colors.HexColor("#257de0"),
                                borderWidth=0, spaceBefore=3, spaceAfter=6),
        "bullet": ParagraphStyle("bullet", parent=base, leftIndent=12, bulletIndent=3, spaceAfter=2),
        "bullet2": ParagraphStyle("bullet2", parent=base, leftIndent=24, bulletIndent=15, spaceAfter=1),
        "title": ParagraphStyle("title", parent=base, fontName="Noto-Bold", fontSize=22, leading=27, spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle", parent=base, fontSize=11, leading=15, textColor=colors.HexColor("#4a5058")),
    }


def _protect_math(src: str, store: list[str]) -> str:
    def disp(m):
        store.append(("D", m.group(1)))
        return f"\u0000M{len(store) - 1}\u0000"

    def inl(m):
        store.append(("I", m.group(2)))
        return f"{m.group(1)}\u0000M{len(store) - 1}\u0000"
    src = re.sub(r"\$\$([\s\S]+?)\$\$", disp, src)
    return re.sub(r"(^|[^\\$])\$([^\n$]+?)\$", inl, src)


def _inline(text: str, math: list) -> str:
    s = escape(text)
    codes: list[str] = []

    def code(m):
        codes.append(m.group(1))
        return f"\u0001C{len(codes) - 1}\u0001"
    s = re.sub(r"`([^`]+)`", code, s)
    s = re.sub(r"\*\*(?=\S)([\s\S]+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(^|[^*])\*([^*\s][^*]*?)\*", r"\1<i>\2</i>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<link href="\2" color="#1b4f8f">\1</link>', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1", s)
    s = re.sub(r"\u0001C(\d+)\u0001", lambda m: f'<font name="Mono" size="8">{codes[int(m.group(1))]}</font>', s)
    return re.sub(r"\u0000M(\d+)\u0000", lambda m: tex_to_markup(math[int(m.group(1))][1]), s)


def _para(markup: str, style) -> Paragraph:
    try:
        return Paragraph(markup, style)
    except Exception:                                 # marcado inesperado: texto plano
        return Paragraph(escape(re.sub(r"<[^>]+>", "", markup)), style)


def markdown_flowables(src: str, st: dict, shift: int = 1) -> list:
    """Markdown (mismo subconjunto que web/assets/js/ui/markdown.js) → flowables."""
    math: list = []
    lines = _protect_math(src.replace("\r\n", "\n"), math).split("\n")
    out: list = []
    i = 0
    is_list = lambda l: re.match(r"^\s*(?:[-*]|\d+\.)\s+", l)
    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", l)
        if m:
            lvl = min(4, len(m.group(1)) + shift)
            out.append(_para(_inline(m.group(2), math), st[f"h{lvl}"]))
            i += 1
            continue
        if re.match(r"^---+\s*$", l):
            out.append(Spacer(1, 4))
            i += 1
            continue
        if re.match(r"^\|.*\|\s*$", l) and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            block = []
            while i < len(lines) and re.match(r"^\|.*\|\s*$", lines[i]):
                block.append(lines[i])
                i += 1
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            rows = [cells(block[0])] + [cells(r) for r in block[2:]]
            data = [[_para(_inline(c, math), st["cellb" if k == 0 else "cell"]) for c in r] for k, r in enumerate(rows)]
            out.append(_table(data, header=True))
            out.append(Spacer(1, 5))
            continue
        if is_list(l):
            n = 0
            while i < len(lines) and lines[i].strip() and (is_list(lines[i]) or re.match(r"^\s{2,}", lines[i])):
                mm_ = re.match(r"^(\s*)(?:([-*])|(\d+)\.)\s+(.*)$", lines[i])
                if mm_:
                    sub = len(mm_.group(1)) >= 2
                    if not sub:
                        n += 1
                    bullet = "•" if mm_.group(2) else f"{mm_.group(3)}."
                    if sub:
                        bullet = "–" if mm_.group(2) else bullet
                    out.append(_para(f"<bullet>{bullet}</bullet>{_inline(mm_.group(4), math)}",
                                     st["bullet2" if sub else "bullet"]))
                elif out:                             # continuación de un elemento
                    prev = out[-1]
                    out[-1] = _para(prev.text + " " + _inline(lines[i].strip(), math), prev.style)
                i += 1
            continue
        if l.startswith(">"):
            block = []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(re.sub(r"^>\s?", "", lines[i]))
                i += 1
            out.append(_para(_inline(" ".join(block), math), st["quote"]))
            continue
        block = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,4}\s|---+\s*$|\|)", lines[i]) \
                and not is_list(lines[i]) and not lines[i].startswith(">"):
            block.append(lines[i])
            i += 1
        para = " ".join(block).strip()
        mm_ = re.fullmatch(r"\u0000M(\d+)\u0000", para)
        if mm_:
            out.append(_para(tex_to_markup(math[int(mm_.group(1))][1]), st["math"]))
        else:
            # las fórmulas en bloque dentro de un párrafo van en su propia línea
            parts = re.split(r"(\u0000M\d+\u0000)", para)
            buf = ""
            for part in parts:
                mk = re.fullmatch(r"\u0000M(\d+)\u0000", part)
                if mk and math[int(mk.group(1))][0] == "D":
                    if buf.strip():
                        out.append(_para(_inline(buf, math), st["base"]))
                    out.append(_para(tex_to_markup(math[int(mk.group(1))][1]), st["math"]))
                    buf = ""
                else:
                    buf += part
            if buf.strip():
                out.append(_para(_inline(buf, math), st["base"]))
    return out


# --------------------------------------------------------------------------- piezas

GRID = colors.HexColor("#d5dae1")
# Noto Sans no tiene estos glifos: se toman de DejaVu
DOT = '<font name="Math">●</font>'
WARN = '<font name="Math">⚠</font> '
HEAD = colors.HexColor("#e8eef6")


def _table(data, header=True, widths=None, align_right_from=None) -> Table:
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    style = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    if align_right_from is not None:
        style.append(("ALIGN", (align_right_from, 1), (-1, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def _fmt_value(v, kind: str, currency: str = "") -> str:
    if v is None:
        return "—"
    if kind in ("rate", "share"):
        return fmt_es(v * 100, 3) + " %"
    if kind == "index":
        return fmt_es(v, 2)
    if kind == "level":
        return fmt_es(v, 3)
    return fmt_es(v, 4)


def _image(b64: str, max_w: float, max_h: float):
    data = b64.split(",", 1)[1] if b64.startswith("data:") else b64
    try:
        raw = base64.b64decode(data, validate=True)
    except Exception as exc:
        raise ExportError("Imagen PNG no válida") from exc
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ExportError("La imagen del gráfico no es un PNG")
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(BytesIO(raw)).getSize()
    scale = min(max_w / w, max_h / h)
    return Image(BytesIO(raw), width=w * scale, height=h * scale)


def _cover(clean, st, par, results) -> list:
    p = clean["preset"]
    out = [Spacer(1, 30 * mm), _para(escape(clean["title"]), st["title"]),
           _para("Informe de resultados sobre Tanner (2017), <i>The Algebraic Galaxy of Simple Macroeconomic "
                 "Models: A Hitchhiker's Guide</i>, IMF WP/17/123.", st["subtitle"]), Spacer(1, 8 * mm)]
    rows = [("Generado", clean["generated"]),
            ("Preset", f"{p.get('label', clean['preset_id'])} ({clean['preset_id']})"),
            ("Notas del preset", p.get("notes", "") or "—"),
            ("Escenarios activos", ", ".join(s["name"] for s in clean["scenarios"] if s["enabled"])),
            ("Regímenes calculados", "; ".join(MODE_LABEL[r["mode"]] for r in results) or "—"),
            ("Gráficos incluidos", str(len(clean["charts"])))]
    if par is not None:
        rows.append(("Comprobación", ("Correcta: " if par["ok"] else "DIFERENCIAS: ")
                     + f"el motor Python de referencia reproduce {par['values']} valores calculados en el "
                       f"navegador (diferencia relativa máxima {par['max_rel_diff']:.1e})."))
    data = [[_para(f"<b>{escape(k)}</b>", st["cell"]), _para(escape(v), st["cell"])] for k, v in rows]
    out.append(_table(data, header=False, widths=[42 * mm, 128 * mm]))
    warn = []
    if any(preset_status(clean, k) == "reconstructed" for k in clean["params"]):
        warn.append("Algunos parámetros de corto plazo de este preset están <b>reconstruidos</b> por ajuste a las "
                    "figuras del paper (D-05): no figuran en ningún Excel original.")
    for c in clean["charts"]:
        if c["banner"]:
            warn.append(f"Panel {c['panel'] + 1}: {escape(c['banner'])}")
    if warn:
        out.append(Spacer(1, 6 * mm))
        out += [_para(WARN + w, st["quote"]) for w in warn]
    out.append(Spacer(1, 6 * mm))
    out.append(_para("Unidades: tasas y ratios en %, niveles en la moneda del preset "
                     f"({escape(clean['units']['currency'] or 'unidades')}). Los gráficos usan las unidades "
                     "elegidas en la interfaz, indicadas en sus ejes. Las restricciones del modelo se avisan sin "
                     "bloquear el cálculo (D-09).", st["small"]))
    out.append(PageBreak())
    return out


def _params_section(clean, st, sym) -> list:
    out = [_para("Parámetros", st["h2"])]
    head = ["Parámetro", "Descripción", "Ec.", "Valor", "Preset"]
    data = [[_para(f"<b>{h}</b>", st["cell"]) for h in head]]
    groups = list(sym["groups"])
    names = sorted(clean["params"], key=lambda n: (groups.index(sym["params"][n]["group"])
                                                   if sym["params"].get(n, {}).get("group") in groups else 99, n))
    for n in names:
        meta = sym["params"].get(n, {})
        kind = "rate" if meta.get("kind") in ("rate", "share") else ("level" if n == "Y_P" else "coef")
        v, pv = clean["params"][n], preset_value(clean, n)
        changed = pv is not None and v is not None and abs(pv - v) > 1e-12
        mark = f" <font color='#c0392b'>{DOT}</font>" if changed else ""
        rec = " <i>(reconstruido)</i>" if preset_status(clean, n) == "reconstructed" else ""
        data.append([_para(tex_to_markup(meta.get("latex", n)), st["cell"]),
                     _para(escape(meta.get("label", n)) + rec, st["cell"]),
                     _para(escape(meta.get("eq", "")), st["cell"]),
                     _para(_fmt_value(v, kind) + mark, st["cellr"]),
                     _para(_fmt_value(pv, kind), st["cellr"])])
    out.append(_table(data, widths=[26 * mm, 80 * mm, 16 * mm, 26 * mm, 26 * mm]))
    out.append(_para(f"<font color='#c0392b'>{DOT}</font> valor modificado respecto al preset.", st["small"]))
    return out


def _scenarios_section(clean, st, sym) -> list:
    scs = [s for s in clean["scenarios"] if s["enabled"]]
    names = [n for n in sym["shocks"] if any(n in s["shocks"] and s["shocks"][n] for s in scs)]
    out = [_para("Escenarios (shocks, % de Y^P o puntos porcentuales)", st["h2"])]
    if not names:
        return out + [_para("Todos los shocks valen 0 en los escenarios activos.", st["base"])]
    w = (174 - 70) / max(1, len(scs))
    data = [[_para("<b>Shock</b>", st["cell"])] + [_para(f"<b>{escape(s['name'])}</b>", st["cell"]) for s in scs]]
    for n in names:
        meta = sym["shocks"][n]
        data.append([_para(f"{tex_to_markup(meta.get('latex', n))} {escape(meta.get('label', n))}", st["cell"])]
                    + [_para(_fmt_value(s["shocks"].get(n, 0.0), "rate"), st["cellr"]) for s in scs])
    out.append(_table(data, widths=[70 * mm] + [w * mm] * len(scs), align_right_from=1))
    return out


def _results_section(res, clean, st, sym) -> list:
    ok = [s for s in res["list"] if "res" in s]
    out = [_para(f"Resultados — {MODE_LABEL[res['mode']]}", st["h2"])]
    out += [_para(escape(n), st["small"]) for n in res["notes"]]
    if not res["list"]:
        return out + [_para("No hay escenarios activos.", st["base"])]
    w = (174 - 66) / len(res["list"])
    head = [_para("<b>Variable</b>", st["cell"]), _para("<b>Ec.</b>", st["cell"])] + \
           [_para(f"<b>{escape(s['name'])}</b>", st["cell"]) for s in res["list"]]
    data = [head]
    keys = [v for v in RESULT_VARS if ok and v in ok[0]["res"]]
    cur = clean["units"]["currency"] or "unidades"
    for v in keys:
        label, kind, eq = var_info(v, sym)
        unit = {"level": f" ({cur})", "index": ""}.get(kind, " (%)")
        data.append([_para(escape(label + unit), st["cell"]), _para(escape(str(eq)), st["cell"])]
                    + [_para(_fmt_value(s["res"].get(v), kind) if "res" in s else escape(s["error"][:80]), st["cellr"])
                       for s in res["list"]])
    out.append(_table(data, widths=[50 * mm, 16 * mm] + [w * mm] * len(res["list"]), align_right_from=2))
    if ok:
        comps = [c for c in COMPONENT_ORDER if any(c in s["res"].get("components", {}) for s in ok)]
        out.append(_para("Descomposición del gap por shock (p. p. de Y^P)", st["h4"]))
        data = [head]
        for cpt in comps:
            data.append([_para(escape(COMPONENT_LABEL.get(cpt, cpt)), st["cell"]), _para("", st["cell"])]
                        + [_para(_fmt_value(s["res"]["components"].get(cpt), "share") if "res" in s else "—", st["cellr"])
                           for s in res["list"]])
        out.append(_table(data, widths=[50 * mm, 16 * mm] + [w * mm] * len(res["list"]), align_right_from=2))
        notes = {}
        for s in ok:
            for n in s["res"].get("notices", []):
                notes.setdefault(n.get("code"), (n, []))[1].append(s["name"])
        if notes:
            out.append(_para("Avisos de restricciones (se avisa sin bloquear, D-09)", st["h4"]))
            for n, where in notes.values():
                out.append(_para(f"<bullet>•</bullet>{escape(n.get('message', ''))} <i>({escape(', '.join(where))})</i>",
                                 st["bullet"]))
    return out


def _chart_section(c, clean, st, frame_w, frame_h, with_explain: bool) -> list:
    out = [_para(escape(f"Panel {c['panel'] + 1} · {c['section_label']} · {c['chart_label']}"), st["h2"])]
    if c["banner"]:
        out.append(_para(WARN + escape(c["banner"]), st["quote"]))
    if c["image_png"]:
        img = _image(c["image_png"], frame_w, frame_h * 0.72)
        out.append(img)
    elif not c["tables"]:
        out.append(_para("Este gráfico no tenía datos que exportar (¿falta pulsar «Calcular»?).", st["base"]))
    if c["units_note"]:
        out.append(_para(escape(c["units_note"]), st["small"]))
    for t in c["tables"]:
        if t["title"]:
            out.append(_para(f"<b>{escape(t['title'])}</b>", st["base"]))
        cols = t["columns"] or [""] * max((len(r) for r in t["rows"]), default=1)
        n = max(len(cols), max((len(r) for r in t["rows"]), default=0))
        cell = lambda v: (_para(escape(fmt_es(v, 4)), st["cellr"]) if isinstance(v, float)
                          else _para(escape("" if v is None else str(v)), st["cell"]))
        data = [[_para(f"<b>{escape(h)}</b>", st["cell"]) for h in cols + [""] * (n - len(cols))]]
        data += [[cell(v) for v in r] + [cell(None)] * (n - len(r)) for r in t["rows"][:400]]
        first = min(60 * mm, frame_w * 0.35)
        rest = (frame_w - first) / max(1, n - 1)
        out.append(_table(data, widths=[first] + [rest] * (n - 1) if n > 1 else [frame_w], align_right_from=1))
        if len(t["rows"]) > 400:
            out.append(_para(f"(Se muestran 400 de {len(t['rows'])} filas; el Excel las incluye todas.)", st["small"]))
        out.append(Spacer(1, 4))
    if c["notices"]:
        out.append(_para("Avisos del panel", st["h4"]))
        out += [_para(f"<bullet>•</bullet>{escape(n['message'])}", st["bullet"]) for n in c["notices"][:20]]
    if with_explain:
        md = explanation_md(c["section"], c["chart"])
        if md:
            out.append(_para("Explicación", st["h3"]))
            out += markdown_flowables(md, st, shift=2)
    return out


# --------------------------------------------------------------------------- documento

def _footer(text: str):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Noto", 7.5)
        canvas.setFillColor(colors.HexColor("#6b7280"))
        canvas.drawString(doc.leftMargin, 9 * mm, text)
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 9 * mm, f"Página {doc.page}")
        canvas.restoreState()
    return draw


def build_pdf(clean: dict, single_chart: bool = False) -> bytes:
    """Informe completo, o (single_chart) una página apaisada con un gráfico."""
    _register_fonts()
    st = _styles()
    sym = symbols()
    opts = clean["options"]
    pagesize = landscape(A4) if single_chart else A4
    buf = BytesIO()
    margin = 16 * mm
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=margin, rightMargin=margin,
                            topMargin=14 * mm, bottomMargin=16 * mm, title=clean["title"],
                            author="Model_Viewer", subject="Tanner (2017), IMF WP/17/123")
    fw, fh = doc.width, doc.height
    story: list = []
    if single_chart:
        if not clean["charts"]:
            raise ExportError("No hay gráfico que exportar")
        c = clean["charts"][0]
        scs = ", ".join(s["name"] for s in clean["scenarios"] if s["enabled"])
        story += _chart_section(c, clean, st, fw, fh * 1.25, with_explain=opts["explanations"])
        story.append(_para(escape(f"{clean['preset'].get('label', clean['preset_id'])} · escenarios: {scs} · "
                                  f"generado el {clean['generated']} · Tanner (2017), IMF WP/17/123"), st["small"]))
    else:
        results = [scenario_results(clean, m) for m in clean["result_modes"]] if opts["results"] else []
        par = parity(clean, results) if results else None
        if opts["cover"]:
            story += _cover(clean, st, par, results)
        if opts["params"]:
            story += _params_section(clean, st, sym)
        if opts["scenarios"]:
            story += _scenarios_section(clean, st, sym)
        for r in results:
            story += _results_section(r, clean, st, sym)
        if opts["charts"]:
            for c in clean["charts"]:
                story.append(PageBreak())
                story += _chart_section(c, clean, st, fw, fh, with_explain=opts["explanations"])
        if opts["notes"]:
            story.append(PageBreak())
            story.append(_para("Notas sobre el paper (erratas e incoherencias detectadas)", st["h2"]))
            story += markdown_flowables(errata_md(), st, shift=2)
        if not story:
            raise ExportError("El informe no tiene ninguna sección: marca al menos una")
    foot = _footer(f"Model_Viewer · Tanner (2017), IMF WP/17/123 · {clean['generated']}")
    doc.build(story, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()
