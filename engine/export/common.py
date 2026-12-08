"""Utilidades comunes de exportación (etapa 10): validación de la petición, etiquetas,
recálculo de resultados con el motor de referencia y comprobación de paridad con el navegador.

La petición llega del navegador a través de PHP (web/api/export_xlsx.php, report_pdf.php):
se valida todo (tipos, tamaños, identificadores) antes de usarlo. Formato en `engine/export/api.py`.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import Path

from engine.model.params import (CALIBRATIONS, EXTENSION_PARAMS, Params, Shocks, load_preset,
                                 preset_ids)
from engine.model.solver import solve

ROOT = Path(__file__).resolve().parents[2]
CONTENT = ROOT / "web" / "content" / "es"
SAFE_ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
PARAM_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,40}$")
SECTION_IDS = ("open", "closed", "steady", "dynamic", "potential")
MODES = ("flexible", "fixed", "closed")
MODE_LABEL = {"flexible": "economía abierta, tipo de cambio flexible",
              "fixed": "economía abierta, tipo de cambio fijo", "closed": "economía cerrada"}

MAX_CHARTS = 4
MAX_SERIES = 300
MAX_POINTS = 20_000          # por serie
MAX_TABLE_ROWS = 5_000
MAX_STR = 400

# Etiquetas de la descomposición del gap (= web/assets/js/ui/sections/macro_charts.js)
COMPONENT_LABEL = {
    "expectations": "Expectativas de inflación", "supply": "Oferta", "fiscal": "Fiscal",
    "monetary": "Monetaria discrecional", "efp_domestic": "efp: vía tasa de interés",
    "efp_exchange": "efp: vía tipo de cambio", "efp": "Presiones financieras externas (efp)",
    "terms_of_trade": "Términos de intercambio",
    "private_demand": "Demanda privada autónoma (dd_c, dd_i)",
    "smoothing": "Suavizado de tasas (ρ · i_{t−1})",
}
COMPONENT_ORDER = ["expectations", "supply", "fiscal", "private_demand", "monetary", "smoothing",
                   "efp_domestic", "efp_exchange", "efp", "terms_of_trade"]
# Variables de la tabla de resultados, en este orden (las que existan en el modo)
RESULT_VARS = ["gap", "pi", "pi_e", "r", "i", "q", "q_index", "rpx", "rpim", "nx_ratio",
               "Y", "C", "I", "G", "X", "IM", "NX"]


class ExportError(ValueError):
    """Petición de exportación no válida (se responde al usuario con el mensaje)."""


def symbols() -> dict:
    return json.loads((CALIBRATIONS / "symbols.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- validación

def _str(v, default="", limit=MAX_STR) -> str:
    if v is None:
        return default
    if not isinstance(v, (str, int, float)):
        raise ExportError("Texto no válido en la petición")
    s = str(v)
    # sin caracteres de control (salvo salto de línea)
    s = "".join(ch for ch in s if ch == "\n" or ord(ch) >= 32)
    return s[:limit]


def _num(v):
    """Número finito, None o error."""
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ExportError("Valor numérico no válido en la petición")
    v = float(v)
    return v if math.isfinite(v) else None


def _cell(v):
    """Celda de tabla o punto de serie: número, texto corto o vacío."""
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        v = float(v)
        return v if math.isfinite(v) else None
    if isinstance(v, (list, tuple)):          # ejes multicategoría de Plotly
        return " · ".join(str(_cell(x)) for x in v[:4])
    return _str(v, limit=200)


def _clean_series(raw) -> list[dict]:
    if not isinstance(raw, list):
        raise ExportError("Series no válidas")
    out = []
    for s in raw[:MAX_SERIES]:
        if not isinstance(s, dict):
            raise ExportError("Serie no válida")
        item = {"name": _str(s.get("name"), "serie", 200), "type": _str(s.get("type"), "scatter", 30),
                "xlabel": _str(s.get("xlabel"), "x", 200), "ylabel": _str(s.get("ylabel"), "y", 200),
                "hidden": bool(s.get("hidden")), "panel": _str(s.get("panel"), "", 30)}
        for key in ("x", "y", "z"):
            v = s.get(key)
            if v is None:
                continue
            if not isinstance(v, list):
                raise ExportError(f"La serie «{item['name']}» no es una lista")
            if key == "z":                    # matriz (mapas de calor)
                item["z"] = [[_cell(c) for c in (row if isinstance(row, list) else [row])[:2000]]
                             for row in v[:2000]]
            else:
                item[key] = [_cell(c) for c in v[:MAX_POINTS]]
        out.append(item)
    return out


def _clean_tables(raw) -> list[dict]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ExportError("Tablas no válidas")
    out = []
    for t in raw[:20]:
        if not isinstance(t, dict) or not isinstance(t.get("rows", []), list):
            raise ExportError("Tabla no válida")
        cols = [_str(c, limit=120) for c in (t.get("columns") or [])[:60]]
        rows = [[_cell(c) for c in (r if isinstance(r, list) else [r])[:60]]
                for r in t.get("rows", [])[:MAX_TABLE_ROWS]]
        out.append({"title": _str(t.get("title"), "", 200), "columns": cols, "rows": rows})
    return out


def clean_request(req: dict) -> dict:
    """Valida y normaliza la petición; nunca se usa un dato del cliente sin pasar por aquí."""
    if not isinstance(req, dict):
        raise ExportError("La petición debe ser un objeto JSON")
    preset_id = req.get("preset_id")
    if not isinstance(preset_id, str) or not SAFE_ID.match(preset_id) \
            or preset_id not in preset_ids():
        raise ExportError("Preset desconocido")
    preset = load_preset(preset_id)
    valid = set(Params.__dataclass_fields__)
    params = {}
    for k, v in (req.get("params") or {}).items():
        if k in valid:
            params[k] = _num(v)
    deep = {k: _num(v) for k, v in list((req.get("deep") or {}).items())[:40]
            if isinstance(k, str) and PARAM_NAME.match(k)}
    shock_names = set(Shocks.__dataclass_fields__)
    scenarios = []
    for k, sc in enumerate((req.get("scenarios") or [])[:4]):
        if not isinstance(sc, dict):
            raise ExportError("Escenario no válido")
        shocks = {n: _num(v) for n, v in (sc.get("shocks") or {}).items() if n in shock_names}
        scenarios.append({"k": k, "name": _str(sc.get("name"), f"Escenario {k}", 60),
                          "enabled": k == 0 or bool(sc.get("enabled")),
                          "shocks": {n: v for n, v in shocks.items() if v is not None}})
    charts = []
    for c in (req.get("charts") or [])[:MAX_CHARTS]:
        if not isinstance(c, dict):
            raise ExportError("Gráfico no válido")
        section = c.get("section")
        chart = c.get("chart")
        if section not in SECTION_IDS or not isinstance(chart, str) or not SAFE_ID.match(chart):
            raise ExportError("Sección o gráfico desconocidos")
        mode = c.get("mode") if c.get("mode") in MODES else None
        img = c.get("image_png")
        if img is not None and (not isinstance(img, str) or len(img) > 12_000_000):
            raise ExportError("Imagen no válida")
        notices = []
        for n in (c.get("notices") or [])[:40]:
            if isinstance(n, dict):
                notices.append({"severity": _str(n.get("severity"), "warn", 10),
                                "message": _str(n.get("message"), "", 600),
                                "code": _str(n.get("code"), "", 60)})
        charts.append({
            "panel": int(_num(c.get("panel")) or 0), "section": section, "chart": chart, "mode": mode,
            "section_label": _str(c.get("section_label"), section, 80),
            "chart_label": _str(c.get("chart_label"), chart, 160),
            "title": _str(c.get("title"), "", 300),
            "banner": _str(c.get("banner"), "", 300),     # p. ej. aviso de datos sintéticos
            "units_note": _str(c.get("units_note"), "", 300),
            "series": _clean_series(c.get("series") or []),
            "tables": _clean_tables(c.get("tables")),
            "image_png": img, "notices": notices,
            "image_ratio": min(3.0, max(0.25, _num(c.get("image_ratio")) or 0.6)),
        })
    js_results = []
    for r in (req.get("js_results") or [])[:12]:
        if isinstance(r, dict) and r.get("mode") in MODES and isinstance(r.get("flat"), dict):
            js_results.append({"mode": r["mode"], "k": int(_num(r.get("k")) or 0),
                               "flat": {str(k)[:80]: _num(v) for k, v in list(r["flat"].items())[:400]
                                        if isinstance(v, (int, float)) and not isinstance(v, bool)}})
    units = req.get("units") if isinstance(req.get("units"), dict) else {}
    opts = req.get("options") if isinstance(req.get("options"), dict) else {}
    modes = [m for m in (req.get("result_modes") or []) if m in MODES][:3]
    return {
        "preset_id": preset_id, "preset": preset, "params": params, "deep": deep,
        "scenarios": scenarios, "charts": charts, "js_results": js_results,
        "result_modes": list(dict.fromkeys(modes)),
        "units": {k: _str(units.get(k), "", 60) for k in ("rates", "flows", "rer", "currency")},
        "options": {k: bool(opts.get(k, True)) for k in
                    ("cover", "params", "scenarios", "results", "charts", "data", "explanations", "notes")},
        "title": _str(req.get("title"), "Model_Viewer · Tanner (2017)", 160),
        "generated": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }


# --------------------------------------------------------------------------- modelo

def make_params(clean: dict) -> Params:
    vals = {k: v for k, v in clean["params"].items() if v is not None}
    return Params(**vals)


def scenario_results(clean: dict, mode: str) -> dict:
    """Resuelve los escenarios activos con el motor Python (referencia), igual que
    `solveScenarios` de web/assets/js/ui/plot.js, incluida la regla D-27."""
    p = make_params(clean)
    notes = []
    ext_off = False
    if mode != "flexible":
        active = [n for n in EXTENSION_PARAMS if getattr(p, n)]
        dd_used = any(sc["enabled"] and (sc["shocks"].get("dd_c") or sc["shocks"].get("dd_i"))
                      for sc in clean["scenarios"])
        ka_used = any(sc["enabled"] and sc["shocks"].get("ka") for sc in clean["scenarios"])  # D-30
        if active or dd_used or ka_used:
            p = Params(**{**{k: v for k, v in p.__dict__.items() if v is not None},
                          **{n: 0.0 for n in EXTENSION_PARAMS}})
            ext_off = True
            notes.append("Las extensiones del modelo ampliado (y ka) se toman como 0 en este modo (D-27, D-30).")
    out = []
    for sc in clean["scenarios"]:
        if not sc["enabled"]:
            continue
        shocks = dict(sc["shocks"])
        if ext_off:
            shocks.update(dd_c=0.0, dd_i=0.0, ka=0.0)
        try:
            out.append({"k": sc["k"], "name": sc["name"], "shocks": shocks,
                        "res": solve(p, Shocks.from_dict(shocks), mode)})
        except Exception as exc:          # se informa en la tabla, no se interrumpe la exportación
            out.append({"k": sc["k"], "name": sc["name"], "shocks": shocks, "error": str(exc)})
    return {"mode": mode, "list": out, "notes": notes}


def _flat(res: dict) -> dict:
    from engine.cli import flatten
    return {k: v for k, v in flatten(res).items() if k != "notices"}


def parity(clean: dict, results: list[dict]) -> dict | None:
    """Máxima diferencia relativa entre los resultados del navegador (JS) y los de Python."""
    if not clean["js_results"]:
        return None
    by = {(r["mode"], s["k"]): _flat(s["res"]) for r in results for s in r["list"] if "res" in s}
    worst, n = 0.0, 0
    for js in clean["js_results"]:
        py = by.get((js["mode"], js["k"]))
        if py is None:
            continue
        for k, v in js["flat"].items():
            if v is None or k not in py:
                continue
            d = abs(py[k] - v) / max(1.0, abs(py[k]))
            worst = max(worst, d)
            n += 1
    return {"max_rel_diff": worst, "values": n, "ok": worst < 1e-9}


def var_info(name: str, sym: dict) -> tuple[str, str, str]:
    """(etiqueta, tipo, ecuación) de una variable endógena."""
    e = sym["endogenous"].get(name, {})
    kind = e.get("kind", "rate")
    if name == "q_index":
        return "Tipo de cambio real (índice, base 100)", "index", "p. 19"
    if name == "pi_e":
        return "Expectativas de inflación", "rate", "12"
    if name == "NX":
        return "Exportaciones netas", "level", "15"
    return e.get("label", name), kind, e.get("eq", "")


def preset_value(clean: dict, name: str):
    e = clean["preset"].get("params", {}).get(name)
    return e.get("value") if isinstance(e, dict) else None


def preset_status(clean: dict, name: str) -> str:
    e = clean["preset"].get("params", {}).get(name)
    return (e.get("status") or "") if isinstance(e, dict) else ""


def explanation_md(section: str, chart: str) -> str | None:
    """Texto de la explicación de un gráfico (misma búsqueda que web/assets/js/ui/explain.js)."""
    if section not in SECTION_IDS or not SAFE_ID.match(chart):
        return None
    for f in (CONTENT / section / f"{chart}.md", CONTENT / "comun" / f"{chart}.md"):
        if f.is_file():
            return f.read_text(encoding="utf-8")
    return None


def errata_md() -> str:
    f = CONTENT / "erratas.md"
    return f.read_text(encoding="utf-8") if f.is_file() else ""


def fmt_es(v, d=3) -> str:
    """Número con coma decimal y separador de miles (presentación en español)."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    if isinstance(v, str):
        return v
    v = round(v, d) + 0.0                 # sin «−0,000»
    s = f"{v:,.{d}f}"
    return s.replace(",", " ").replace(".", ",")


def safe_filename(text: str, ext: str) -> str:
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")[:60] or "model_viewer"
    return f"{base}.{ext}"
