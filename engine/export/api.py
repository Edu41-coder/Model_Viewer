"""Punto de entrada de las exportaciones (etapa 10): `engine.cli export` (JSON por stdin).

Petición (todas las claves se validan en engine/export/common.py:clean_request):
    {"kind": "xlsx" | "chart_pdf" | "report",
     "preset_id": id, "params": {...}, "deep": {...},
     "scenarios": [{"name", "enabled", "shocks": {...}}] (4),
     "result_modes": ["flexible" | "fixed" | "closed", ...],   regímenes de la tabla de resultados
     "js_results": [{"mode", "k", "flat": {...}}],               resultados del navegador (paridad)
     "units": {"rates", "flows", "rer", "currency"},
     "options": {"cover", "params", "scenarios", "results", "charts", "explanations", "notes"},
     "charts": [{"panel", "section", "chart", "mode", "section_label", "chart_label", "title",
                 "units_note", "banner", "notices": [...], "image_png": "data:image/png;base64,…",
                 "series": [{"name", "type", "x", "y", "z", "xlabel", "ylabel", "hidden"}],
                 "tables": [{"title", "columns", "rows"}]}]}
Respuesta: {"ok": true, "filename", "mime", "data_b64"}. No se escriben ficheros temporales (D-29).
"""
from __future__ import annotations

import base64

from engine.export.common import ExportError, clean_request, safe_filename

MIME = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf"}


def run(req: dict) -> dict:
    kind = req.get("kind") if isinstance(req, dict) else None
    if kind not in ("xlsx", "chart_pdf", "report"):
        raise ExportError("Tipo de exportación desconocido (xlsx, chart_pdf o report)")
    clean = clean_request(req)
    stamp = clean["generated"].replace("/", "").replace(":", "").replace(" ", "_")
    if kind == "xlsx":
        from engine.export.xlsx import build_xlsx
        data, ext = build_xlsx(clean), "xlsx"
        name = (f"{clean['charts'][0]['chart_label']}" if len(clean["charts"]) == 1 else "paneles")
    else:
        from engine.export.report_pdf import build_pdf
        data, ext = build_pdf(clean, single_chart=kind == "chart_pdf"), "pdf"
        name = clean["charts"][0]["chart_label"] if kind == "chart_pdf" else "informe"
    return {"filename": safe_filename(f"model_viewer_{clean['preset_id']}_{name}_{stamp}", ext),
            "mime": MIME[ext], "size": len(data), "data_b64": base64.b64encode(data).decode("ascii")}
