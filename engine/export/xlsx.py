"""Exportación a Excel con openpyxl (etapa 10).

Libro con: Información, Parámetros, Escenarios, Resultados por régimen (recalculados con el
motor Python de referencia) y una hoja de datos por gráfico exportado.
Las tasas se guardan como fracciones con formato de porcentaje (el valor exacto se conserva).
"""
from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from engine.export.common import (COMPONENT_LABEL, COMPONENT_ORDER, MODE_LABEL, RESULT_VARS,
                                  parity, preset_status, preset_value, scenario_results,
                                  symbols, var_info)

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=13)
MUTED = Font(italic=True, color="5F6670")
HEAD_FILL = PatternFill("solid", fgColor="E8EEF6")
PCT = "0.000%"
NUM = "#,##0.000"
WRAP = Alignment(wrap_text=True, vertical="top")


def _header(ws, row: int, values: list[str]) -> None:
    for j, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=j, value=v)
        c.font = BOLD
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")


def _put(ws, row: int, values: list) -> None:
    for j, v in enumerate(values, start=1):
        ws.cell(row=row, column=j, value=v)


def _widths(ws, widths: dict[int, float]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = w


def _sheet_title(name: str, used: set[str]) -> str:
    bad = '[]:*?/\\'
    base = "".join("_" if ch in bad else ch for ch in name)[:31] or "Hoja"
    out, k = base, 2
    while out in used:
        out = f"{base[:28]} {k}"
        k += 1
    used.add(out)
    return out


def _info(ws, clean: dict, par: dict | None) -> None:
    preset = clean["preset"]
    ws["A1"] = clean["title"]
    ws["A1"].font = TITLE
    rows = [
        ("Generado", clean["generated"]),
        ("Fuente del modelo", "Tanner (2017), «The Algebraic Galaxy of Simple Macroeconomic Models: "
                              "A Hitchhiker's Guide», IMF WP/17/123"),
        ("Preset de calibración", f"{preset.get('label', clean['preset_id'])} ({clean['preset_id']})"),
        ("Notas del preset", preset.get("notes", "")),
        ("Unidades de la interfaz", f"tasas: {clean['units']['rates']}; flujos: {clean['units']['flows']}; "
                                    f"tipo de cambio real: {clean['units']['rer']}; moneda: {clean['units']['currency']}"),
        ("Unidades de este libro", "Parámetros y resultados: tasas y ratios como porcentaje (valor exacto "
                                   "guardado como fracción); niveles en la moneda del preset. Hojas de datos: "
                                   "las unidades del gráfico, indicadas en cada columna."),
    ]
    if any(preset_status(clean, k) == "reconstructed" for k in clean["params"]):
        rows.append(("Aviso", "Algunos parámetros de corto plazo están RECONSTRUIDOS por ajuste a las "
                              "figuras del paper (D-05): no figuran en ningún Excel original."))
    for c in clean["charts"]:
        if c["banner"]:
            rows.append((f"Aviso del panel {c['panel'] + 1}", c["banner"]))
    if par is not None:
        rows.append(("Comprobación de paridad",
                     f"{'Correcta' if par['ok'] else 'DIFERENCIAS'}: el motor Python reproduce {par['values']} "
                     f"valores calculados en el navegador (diferencia relativa máxima {par['max_rel_diff']:.1e})."))
    for i, (k, v) in enumerate(rows, start=3):
        ws.cell(row=i, column=1, value=k).font = BOLD
        ws.cell(row=i, column=2, value=v).alignment = WRAP
    _widths(ws, {1: 28, 2: 110})


def _params(ws, clean: dict, sym: dict) -> None:
    _header(ws, 1, ["Grupo", "Parámetro", "Símbolo (LaTeX)", "Descripción", "Ec.", "Valor",
                    "Valor del preset", "Modificado", "Estado"])
    groups = sym["groups"]
    names = sorted(clean["params"], key=lambda n: (list(groups).index(sym["params"].get(n, {}).get("group", "dynamic"))
                                                   if sym["params"].get(n, {}).get("group") in groups else 99, n))
    row = 2
    for n in names:
        meta = sym["params"].get(n, {})
        v = clean["params"][n]
        pv = preset_value(clean, n)
        _put(ws, row, [groups.get(meta.get("group"), ""), n, meta.get("latex", n),
                   f"{meta.get('label', '')}. {meta.get('desc', '')}".strip(". "), meta.get("eq", ""), v, pv,
                   "sí" if (pv is not None and v is not None and abs(pv - v) > 1e-12) else "",
                   "reconstruido (D-05)" if preset_status(clean, n) == "reconstructed" else ""])
        fmt = PCT if meta.get("kind") in ("rate", "share") else "0.000000"
        if n == "Y_P":
            fmt = NUM
        ws.cell(row=row, column=6).number_format = fmt
        ws.cell(row=row, column=7).number_format = fmt
        row += 1
    if clean["deep"]:
        row += 1
        ws.cell(row=row, column=1, value="Parámetros profundos (sección 3, estado estacionario)").font = BOLD
        for n, v in sorted(clean["deep"].items()):
            row += 1
            meta = sym["params"].get(n, {})
            ws.cell(row=row, column=2, value=n)
            ws.cell(row=row, column=3, value=meta.get("latex", n))
            ws.cell(row=row, column=4, value=meta.get("label", ""))
            ws.cell(row=row, column=5, value=meta.get("eq", ""))
            ws.cell(row=row, column=6, value=v).number_format = "0.000000"
    ws.freeze_panes = "C2"
    _widths(ws, {1: 26, 2: 14, 3: 16, 4: 60, 5: 8, 6: 14, 7: 14, 8: 11, 9: 20})


def _scenarios(ws, clean: dict, sym: dict) -> None:
    scs = [s for s in clean["scenarios"] if s["enabled"]]
    _header(ws, 1, ["Shock", "Símbolo", "Ec."] + [s["name"] for s in scs])
    names = [n for n in sym["shocks"] if any(n in s["shocks"] for s in scs)]
    for i, n in enumerate(names, start=2):
        meta = sym["shocks"][n]
        _put(ws, i, [meta.get("label", n), meta.get("latex", n), meta.get("eq", "")]
                  + [s["shocks"].get(n, 0.0) for s in scs])
        for j in range(len(scs)):
            ws.cell(row=i, column=4 + j).number_format = PCT
    if not names:
        _put(ws, 2, ["Todos los shocks valen 0 en los escenarios activos."])
    ws.freeze_panes = "D2"
    _widths(ws, {1: 34, 2: 18, 3: 8, **{4 + j: 22 for j in range(len(scs))}})


def _results(ws, res: dict, sym: dict, clean: dict) -> None:
    ok = [s for s in res["list"] if "res" in s]
    ws["A1"] = f"Resultados — {MODE_LABEL[res['mode']]} (motor Python de referencia)"
    ws["A1"].font = TITLE
    for k, n in enumerate(res["notes"]):
        ws.cell(row=2 + k, column=1, value=n).font = MUTED
    r0 = 3 + len(res["notes"])
    _header(ws, r0, ["Variable", "Clave", "Ec.", "Unidad"] + [s["name"] for s in res["list"]])
    row = r0 + 1
    keys = [v for v in RESULT_VARS if ok and v in ok[0]["res"]]
    for v in keys:
        label, kind, eq = var_info(v, sym)
        unit = {"level": clean["units"]["currency"] or "moneda del preset", "index": "índice"}.get(kind, "%")
        ws.cell(row=row, column=1, value=label)
        ws.cell(row=row, column=2, value=v)
        ws.cell(row=row, column=3, value=eq)
        ws.cell(row=row, column=4, value=unit)
        for j, s in enumerate(res["list"]):
            c = ws.cell(row=row, column=5 + j, value=s["res"].get(v) if "res" in s else s.get("error"))
            c.number_format = {"level": NUM, "index": "0.000"}.get(kind, PCT)
        row += 1
    if ok:
        row += 1
        ws.cell(row=row, column=1, value="Descomposición del gap por shock (Fig. 1 y 4)").font = BOLD
        row += 1
        comps = [c for c in COMPONENT_ORDER if any(c in s["res"].get("components", {}) for s in ok)]
        for cpt in comps:
            ws.cell(row=row, column=1, value=COMPONENT_LABEL.get(cpt, cpt))
            ws.cell(row=row, column=2, value=f"components.{cpt}")
            ws.cell(row=row, column=4, value="% de Y^P")
            for j, s in enumerate(res["list"]):
                if "res" in s:
                    ws.cell(row=row, column=5 + j, value=s["res"]["components"].get(cpt)).number_format = PCT
            row += 1
        row += 1
        ws.cell(row=row, column=1, value="Avisos de restricciones (se avisa sin bloquear, D-09)").font = BOLD
        for s in ok:
            for n in s["res"].get("notices", []):
                row += 1
                ws.cell(row=row, column=1, value=s["name"])
                ws.cell(row=row, column=2, value=n.get("code"))
                ws.cell(row=row, column=3, value=n.get("ref"))
                ws.cell(row=row, column=5, value=n.get("message")).alignment = WRAP
    ws.freeze_panes = ws.cell(row=r0 + 1, column=5)
    _widths(ws, {1: 44, 2: 24, 3: 8, 4: 18, **{5 + j: 22 for j in range(len(res["list"]))}})


def _shared_x(series: list[dict]) -> list | None:
    """Eje x común a todas las series (para la disposición en columnas), o None."""
    xs = [s.get("x") for s in series]
    if not series or any(x is None or s.get("z") is not None for x, s in zip(xs, series)):
        return None
    first = xs[0]
    return first if all(x == first for x in xs[1:]) and len(first) <= 20000 else None


def _chart_sheet(ws, c: dict) -> None:
    ws["A1"] = f"Panel {c['panel'] + 1} · {c['section_label']} · {c['chart_label']}"
    ws["A1"].font = TITLE
    lines = [c["title"], c["units_note"], c["banner"]]
    row = 2
    for t in filter(None, lines):
        ws.cell(row=row, column=1, value=t).font = MUTED
        row += 1
    row += 1
    series = c["series"]
    x = _shared_x(series)
    if x is not None:
        xl = series[0]["xlabel"]
        _header(ws, row, [xl] + [s["name"] + (" (oculta en el gráfico)" if s["hidden"] else "")
                                 + (f" — {s['ylabel']}" if s["ylabel"] and len({t['ylabel'] for t in series}) > 1 else "")
                                 for s in series])
        if len({t["ylabel"] for t in series}) == 1 and series[0]["ylabel"]:
            ws.cell(row=row - 1, column=1, value=f"Eje vertical: {series[0]['ylabel']}").font = MUTED
        for i, xv in enumerate(x):
            row += 1
            ws.cell(row=row, column=1, value=xv)
            for j, s in enumerate(series):
                y = s.get("y") or []
                ws.cell(row=row, column=2 + j, value=y[i] if i < len(y) else None)
        _widths(ws, {1: 22, **{2 + j: 20 for j in range(len(series))}})
        row += 2
    elif series:
        has_z = any(s.get("z") is not None for s in series)
        _header(ws, row, ["Serie", "Eje x", "Eje y", "x", "y"] + (["z"] if has_z else []) + ["Oculta"])
        for s in series:
            if s.get("z") is not None:          # mapa de calor: una fila por celda
                xs, ys = s.get("x") or [], s.get("y") or []
                for i, zr in enumerate(s["z"]):
                    for j, zv in enumerate(zr):
                        row += 1
                        _put(ws, row, [s["name"], s["xlabel"], s["ylabel"], xs[j] if j < len(xs) else j,
                                   ys[i] if i < len(ys) else i, zv, "sí" if s["hidden"] else ""])
                continue
            xs, ys = s.get("x") or [], s.get("y") or []
            for i in range(max(len(xs), len(ys))):
                row += 1
                _put(ws, row, [s["name"], s["xlabel"], s["ylabel"], xs[i] if i < len(xs) else None,
                           ys[i] if i < len(ys) else None] + ([None] if has_z else []) + ["sí" if s["hidden"] else ""])
        _widths(ws, {1: 34, 2: 26, 3: 26, 4: 14, 5: 14, 6: 14, 7: 8})
        row += 2
    for t in c["tables"]:
        if t["title"]:
            ws.cell(row=row, column=1, value=t["title"]).font = BOLD
            row += 1
        _header(ws, row, t["columns"])
        for r in t["rows"]:
            row += 1
            for j, v in enumerate(r, start=1):
                ws.cell(row=row, column=j, value=v)
        row += 2
        _widths(ws, {j: 18 for j in range(1, max(2, len(t["columns"]) + 1))} | {1: 34})
    if not series and not c["tables"]:
        ws.cell(row=row, column=1, value="Este gráfico no tenía datos que exportar (¿falta pulsar «Calcular»?).")
    if c["notices"]:
        row += 1
        ws.cell(row=row, column=1, value="Avisos del panel").font = BOLD
        for n in c["notices"]:
            row += 1
            ws.cell(row=row, column=1, value=n["code"])
            ws.cell(row=row, column=2, value=n["message"]).alignment = WRAP


def build_xlsx(clean: dict) -> bytes:
    sym = symbols()
    wb = Workbook()
    used: set[str] = set()
    ws = wb.active
    ws.title = _sheet_title("Información", used)
    results = [scenario_results(clean, m) for m in clean["result_modes"]]
    _info(ws, clean, parity(clean, results))
    for c in clean["charts"]:
        _chart_sheet(wb.create_sheet(_sheet_title(f"P{c['panel'] + 1} {c['chart_label']}", used)), c)
    _params(wb.create_sheet(_sheet_title("Parámetros", used)), clean, sym)
    _scenarios(wb.create_sheet(_sheet_title("Escenarios", used)), clean, sym)
    names = {"flexible": "Resultados flexible", "fixed": "Resultados fijo", "closed": "Resultados cerrada"}
    for r in results:
        _results(wb.create_sheet(_sheet_title(names[r["mode"]], used)), r, sym, clean)
    buf = BytesIO()
    wb.properties.creator = "Model_Viewer"
    wb.properties.title = clean["title"]
    wb.save(buf)
    return buf.getvalue()
