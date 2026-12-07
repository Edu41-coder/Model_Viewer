"""Exportaciones (etapa 10): Excel, PDF de un gráfico, informe PDF y conversión de fórmulas."""
import base64
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook
from PIL import Image

from engine.cli import flatten
from engine.export.api import run
from engine.export.common import ExportError, clean_request, fmt_es, parity, scenario_results
from engine.export.report_pdf import markdown_flowables, tex_to_markup, _styles, _register_fonts
from engine.model.params import load_preset, params_from_preset
from engine.model.solver import solve

ROOT = Path(__file__).resolve().parents[1]


def _png() -> str:
    b = io.BytesIO()
    Image.new("RGB", (400, 250), (230, 240, 250)).save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _request(kind="xlsx", preset="paper_open", **kw) -> dict:
    pr = load_preset(preset)
    params = {k: v["value"] for k, v in pr["params"].items() if isinstance(v, dict) and "value" in v}
    req = {
        "kind": kind, "preset_id": preset, "params": params, "deep": {"A_N": 0.15565},
        "scenarios": [{"name": "Base", "enabled": True, "shocks": {}},
                      {"name": "Alt. 1", "enabled": True, "shocks": {"ln_tt": -0.04}},
                      {"name": "Alt. 2", "enabled": True, "shocks": {"ln_tt": -0.04, "efp": 0.04}},
                      {"name": "Alt. 3", "enabled": False, "shocks": {"gp": 0.01}}],
        "result_modes": ["flexible", "fixed", "closed"],
        "units": {"rates": "%", "flows": "% de Y^P", "rer": "índice", "currency": "unidades"},
        "options": {}, "charts": [
            {"panel": 0, "section": "open", "chart": "isrr", "mode": "flexible",
             "section_label": "1 · Economía abierta", "chart_label": "IS / RR (Fig. 5)", "title": "IS/RR",
             "image_png": _png(), "notices": [{"severity": "warn", "message": "aviso", "code": "x"}],
             "series": [{"name": "IS", "x": [-1, 0, 1], "y": [3, 2, 1], "xlabel": "gap (%)", "ylabel": "r (%)"},
                        {"name": "RR", "x": [-1, 0, 1], "y": [1, 2, 3], "xlabel": "gap (%)", "ylabel": "r (%)",
                         "hidden": True}]},
            {"panel": 1, "section": "steady", "chart": "table", "section_label": "3", "chart_label": "Ratios",
             "series": [], "tables": [{"title": "LP", "columns": ["Variable", "Valor"], "rows": [["K/Y", 3.7]]}]},
        ],
    }
    req.update(kw)
    return req


def test_xlsx_has_expected_sheets_and_exact_results():
    res = run(_request("xlsx"))
    wb = load_workbook(io.BytesIO(base64.b64decode(res["data_b64"])))
    names = wb.sheetnames
    assert names[0] == "Información"
    assert {"Parámetros", "Escenarios", "Resultados flexible", "Resultados fijo", "Resultados cerrada"} <= set(names)
    assert any(n.startswith("P1 ") for n in names) and any(n.startswith("P2 ") for n in names)
    ws = wb["Resultados flexible"]
    rows = {r[1]: r for r in ws.iter_rows(values_only=True) if r and r[1]}
    # Fig. 4 alt(i): gap −0,55 %; valor exacto del motor guardado como fracción
    exp = solve(params_from_preset("paper_open"), {"ln_tt": -0.04}, "flexible")["gap"]
    assert rows["gap"][5] == pytest.approx(exp, abs=1e-15)
    assert abs(exp + 0.0055) < 1e-4
    p1 = wb[[n for n in names if n.startswith("P1 ")][0]]
    vals = [r for r in p1.iter_rows(values_only=True)]
    assert any(r[:3] == ("gap (%)", "IS", "RR (oculta en el gráfico)") for r in vals)
    assert res["filename"].endswith(".xlsx")


def test_pdfs_are_built():
    for kind in ("chart_pdf", "report"):
        res = run(_request(kind, options={"notes": True}))
        data = base64.b64decode(res["data_b64"])
        assert data.startswith(b"%PDF") and len(data) > 20_000


def test_parity_with_browser_results():
    req = _request("xlsx")
    p = params_from_preset("paper_open")
    js = [{"mode": "flexible", "k": 1,
           "flat": {k: v for k, v in flatten(solve(p, {"ln_tt": -0.04}, "flexible")).items() if k != "notices"}}]
    clean = clean_request({**req, "js_results": js})
    par = parity(clean, [scenario_results(clean, "flexible")])
    assert par["ok"] and par["values"] > 20
    js[0]["flat"]["gap"] += 1e-3
    par = parity(clean_request({**req, "js_results": js}), [scenario_results(clean, "flexible")])
    assert not par["ok"]


def test_extensions_ignored_outside_flexible():
    """D-27 también en Python: Macronia en la cerrada y con tipo fijo se calcula sin extensiones."""
    clean = clean_request(_request("xlsx", preset="macronia_expanded"))
    for mode in ("closed", "fixed"):
        r = scenario_results(clean, mode)
        assert r["notes"] and all("res" in s for s in r["list"])


@pytest.mark.parametrize("bad", [
    {"preset_id": "../etc/passwd"},
    {"kind": "otra"},
    {"charts": [{"section": "../../x", "chart": "isrr"}]},
    {"charts": [{"section": "open", "chart": "Isrr; rm"}]},
])
def test_rejects_invalid_requests(bad):
    with pytest.raises(ExportError):
        run({**_request("xlsx"), **bad})


def test_rejects_non_png_image():
    req = _request("chart_pdf")
    req["charts"][0]["image_png"] = "data:image/png;base64," + base64.b64encode(b"<svg></svg>").decode()
    with pytest.raises(ExportError):
        run(req)


def test_tex_conversion():
    m = tex_to_markup(r"r_t=\bar r+\frac{k\,gap_t-\left[fp_t\right]}{D}")
    assert "<sub>t</sub>" in m and "r̄" in m and ")/D" in m and " = " in m
    assert "β<sub>π</sub>" in tex_to_markup(r"\beta_\pi")
    assert "<super>DISC</super>" in tex_to_markup(r"r^{DISC}")
    assert "suma de impulsos" in tex_to_markup(r"\text{suma de impulsos}")
    # nunca lanza, aunque la fórmula esté mal formada
    assert tex_to_markup(r"\frac{a}{") and tex_to_markup("}{_^")


def test_all_explanations_convert(monkeypatch):
    """Todas las explicaciones y las erratas se convierten a PDF sin errores de marcado
    (sin recurrir al texto plano de respaldo de `_para`)."""
    from reportlab.platypus import Paragraph
    import engine.export.report_pdf as rp
    monkeypatch.setattr(rp, "_para", lambda markup, style: Paragraph(markup, style))
    _register_fonts()
    st = _styles()
    files = list((ROOT / "web" / "content" / "es").rglob("*.md"))
    assert len(files) >= 34
    for f in files:
        flow = rp.markdown_flowables(f.read_text(encoding="utf-8"), st)
        assert flow, f
        for fl in flow:
            fl.wrap(480, 800)          # fuerza el análisis del marcado de cada párrafo


def test_fmt_es():
    assert fmt_es(-1e-9, 3) == "0,000"
    assert fmt_es(1234.5, 1) == "1 234,5"


def test_cli_export_always_answers_json():
    r = subprocess.run([sys.executable, "-I", "-m", "engine.cli", "export"], input="[1,2]",
                       capture_output=True, text=True, cwd=ROOT)
    out = json.loads(r.stdout)
    assert out["ok"] is False and out["error"]
