"""Extrae las calibraciones de los Excel de Tanner a engine/calibrations/*.json.

Uso:
    .venv/bin/python -m engine.tools.extract_calibration          # escribe los JSON
    .venv/bin/python -m engine.tools.extract_calibration --check  # solo compara, no escribe

Cada parámetro se guarda como {"value", "status", "source"}:
    status = "excel"          valor de entrada leído de una celda
             "excel_derived"  celda con fórmula (valor calculado por Excel)
             "transformed"    celda leída y transformada (p.ej. sigma_cyc = 1 - celda)
             "reconstructed"  no está en ningún Excel; ajustado a una figura del paper
             "paper"          valor fijado por el texto/ecuaciones del paper
             "default"        valor neutro (desactiva una extensión del modelo)
             "sheet_formula"  coeficiente implícito en una fórmula de la hoja (no es una celda)
             "coherent"       recalculado para cumplir la igualación salarial (D-17);
                              el valor de la hoja se guarda en "sheet_long_run"
Los ficheros de data/ se abren en modo solo lectura y nunca se modifican.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "engine" / "calibrations"

F_CLOSED = "Tanner HHG CLOSED ECON VERSION FOR RELEASE FEB2017.xlsx"
F_FIXED = "Tanner Small Model Fixed Exchange Rate.xlsx"
F_EXPANDED = "TANNER EXPANDED SIMPLE MODEL FOR WEB MAY2017.xlsx"

S_CLOSED = "MAIN CLOSED ECONOMY"
S_FIXED = "Main Dashboard"
S_EXPANDED = "OPTIONAL FULL MODEL APPENDIX"

_BOOKS: dict[str, openpyxl.Workbook] = {}


def _book(fname: str) -> openpyxl.Workbook:
    if fname not in _BOOKS:
        _BOOKS[fname] = openpyxl.load_workbook(DATA / fname, data_only=True, read_only=True)
    return _BOOKS[fname]


def _formula_cells(fname: str, sheet: str) -> set[str]:
    wb = openpyxl.load_workbook(DATA / fname, data_only=False, read_only=True)
    ws = wb[sheet]
    out = set()
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("="):
                out.add(c.coordinate)
    return out


_FORMULAS: dict[tuple[str, str], set[str]] = {}


def cell(fname: str, sheet: str, ref: str, transform: str | None = None) -> dict:
    """Lee una celda y devuelve la entrada de parámetro con su procedencia."""
    v = _book(fname)[sheet][ref].value
    if not isinstance(v, (int, float)):
        raise ValueError(f"{fname}!{sheet}!{ref} no es numérica: {v!r}")
    key = (fname, sheet)
    if key not in _FORMULAS:
        _FORMULAS[key] = _formula_cells(fname, sheet)
    status = "excel_derived" if ref in _FORMULAS[key] else "excel"
    src = f"{fname}!{sheet}!{ref}"
    value = float(v)
    if transform == "one_minus":
        value = 1.0 - value
        status = "transformed"
        src += " (1 - celda)"
    return {"value": value, "status": status, "source": src}


def fixed(value: float, status: str, source: str) -> dict:
    return {"value": float(value), "status": status, "source": source}


def default(value: float) -> dict:
    return fixed(value, "default", "Extensión desactivada (valor neutro)")


# --------------------------------------------------------------------------- presets

def preset_paper_closed() -> dict:
    c = lambda ref, t=None: cell(F_CLOSED, S_CLOSED, ref, t)
    return {
        "id": "paper_closed",
        "label": "Paper — economía cerrada (Fig. 1–2)",
        "mode": "closed",
        "notes": "Calibración exacta de la hoja de Tanner (FEB2017).",
        "params": {
            "A": c("C3"), "rho_time": c("C4"), "tau": c("C5"), "L": c("C6"),
            "delta": c("C7"), "alpha": c("C8"),
            "K_SS": c("C9"), "Y_P": c("C10"), "psi": c("C14"), "c_lr": c("G8"),
            "gamma": c("F19"),
            "sigma_cyc": c("I8", "one_minus"), "phi_Ir": c("H14"),
            "pi_star": c("C19"), "r_bar": c("C20"),
            "beta_pi": c("F32"), "beta_gap": c("H32"), "eta": c("F38"),
        },
        "reference": [
            _ref_closed("base", "R"), _ref_closed("alt(i)", "T"), _ref_closed("alt(ii)", "V"),
        ],
    }


def _ref_closed(label: str, col: str) -> dict:
    c = lambda row: _book(F_CLOSED)[S_CLOSED][f"{col}{row}"].value
    return {
        "id": label, "source": f"{F_CLOSED}!{S_CLOSED}!columna {col}", "tolerance": 1e-9,
        "shocks": {"gp": c(4), "tp": c(5), "ss": c(8), "pie_gap": c(9), "r_disc": c(12)},
        "expected": {"gap": c(37), "pi": c(43), "r": c(48),
                     "Y": c(51), "C": c(52), "I": c(53), "G": c(54)},
    }


def _long_run_open(fname: str, sheet: str) -> dict:
    c = lambda ref: cell(fname, sheet, ref)
    return {
        "A_N": c("C3"), "A_X": c("C4"), "tau": c("C6"), "L": c("C7"), "L_N": c("C8"),
        "delta": c("C10"), "alpha": c("C11"),
        "K_SS": c("C12"), "Y_P": c("C13"),
        "c_lr": c("C17"), "psi": c("C18"), "gamma": c("C19"),
        "nx": c("C20"), "x": c("C21"), "im": c("C22"),
        "r_bar": c("C34"), "r_ext_bar": c("C35"), "rp_bar": c("C36"), "P_X": c("C39"),
    }


SHEET_LABOR_KEYS = ("A_N", "A_X", "L_N")


def apply_coherent_labor(preset: dict) -> dict:
    """D-17: sustituye (A_N, A_X, L_N) de la hoja por la calibración con igualación salarial.

    Los valores originales de la hoja se conservan en preset["sheet_long_run"]."""
    from engine.model.steady_state import coherent_labor_calibration

    p = preset["params"]
    v = {k: e["value"] for k, e in p.items()}
    coh = coherent_labor_calibration(v["Y_P"], v["x"], v["P_X"], v["L"], v["alpha"],
                                     v["tau"], v["r_bar"], v["delta"])
    preset["sheet_long_run"] = {k: p[k] for k in SHEET_LABOR_KEYS}
    src = ("D-17: calibración coherente con la igualación salarial (ec. 47) que conserva "
           "Y^P, x, ψ y K/Y de la hoja")
    for k in SHEET_LABOR_KEYS:
        p[k] = fixed(coh[k], "coherent", src)
    preset["labor_mode"] = "wage_equalization"
    return preset


def preset_paper_open() -> dict:
    c = lambda ref, t=None: cell(F_FIXED, S_FIXED, ref, t)
    cc = lambda ref: cell(F_CLOSED, S_CLOSED, ref)
    rec = "Reconstruido: ajuste a las cifras de la Fig. 6 del paper (ver docs/decisions.md D-05)"
    params = _long_run_open(F_FIXED, S_FIXED)
    params.update({
        "pi_star": c("C31"),
        "sigma_cyc": c("I8", "one_minus"), "phi_Ir": c("H14"), "nu": c("I26"),
        "eta_x": fixed(0.4, "reconstructed", rec),
        "eta_im": fixed(-0.4, "reconstructed", rec),
        "im_cyc": fixed(0.3, "reconstructed", rec),
        "theta": fixed(0.1, "reconstructed", rec),
        "beta_pi": cc("F32"), "beta_gap": cc("H32"), "eta": cc("F38"),
        "beta_efp": fixed(1.0, "paper", "Ec. (25): coeficiente unitario de efp"),
        "tau_cyc": fixed(params["tau"]["value"], "paper", "Ec. (24): mismo tau"),
        "phi_Cr": default(0.0), "phi_Icyc": default(0.0), "g_cyc": default(0.0),
        "spread_0": default(0.0), "spread_gap": default(0.0), "spread_policy": default(0.0),
        "spread_efp": default(0.0), "rho_smooth": default(0.0),
    })
    return {
        "id": "paper_open",
        "label": "Paper — economía abierta (Fig. 4–6)",
        "mode": "flexible",
        "notes": ("Largo plazo exacto (libro 'Fixed Exchange Rate'); parámetros de corto plazo "
                  "de Taylor/Phillips del libro cerrado; eta_x, eta_im, im_cyc y theta reconstruidos."),
        "params": params,
        "reference": [_ref_open_fig6()],
    }


def _ref_open_fig6() -> list | dict:
    # Cifras publicadas en la Fig. 4 y 6 del paper (redondeadas en la figura).
    return {
        "id": "fig6", "source": "ssrn-3014034.pdf, Fig. 4 y 6 (cifras redondeadas)",
        "tolerance": {"rates": 0.0006, "levels": 0.006, "components": 0.00005},
        "gap_components": {"ln_tt": {"shocks": {"ln_tt": -0.04}, "expected": -0.0055},
                           "efp": {"shocks": {"efp": 0.04}, "expected": -0.0098}},
        "scenarios": [
            {"id": "base", "shocks": {},
             "expected": {"gap": 0.0, "pi": 0.03, "r": 0.02, "q": 0.0,
                          "Y": 18.33, "C": 11.92, "I": 3.34, "G": 2.75, "X": 1.45, "IM": 1.12}},
            {"id": "alt(i)", "shocks": {"ln_tt": -0.04},
             "expected": {"gap": -0.0055, "pi": 0.022, "r": 0.013, "q": 0.007,
                          "rpx": -0.032, "rpim": 0.008,
                          "Y": 18.23, "C": 11.89, "I": 3.41, "G": 2.75, "X": 1.21, "IM": 1.04}},
            {"id": "alt(ii)", "shocks": {"ln_tt": -0.04, "efp": 0.04},
             "expected": {"gap": -0.0153, "pi": 0.012, "r": 0.043, "q": 0.017,
                          "rpx": -0.022, "rpim": 0.018,
                          "Y": 18.05, "C": 11.85, "I": 3.08, "G": 2.75, "X": 1.29, "IM": 0.91}},
        ],
    }


def preset_fixed_er() -> dict:
    c = lambda ref, t=None: cell(F_FIXED, S_FIXED, ref, t)
    params = _long_run_open(F_FIXED, S_FIXED)
    params.update({
        "pi_ext_bar": c("C31"), "pi_star": c("C31"),
        "sigma_cyc": c("I8", "one_minus"), "phi_Ir": c("H14"),
        "eta_x": c("F26"), "nu": c("I26"), "im_cyc": c("F32"), "eta_im": c("I32"),
        "beta_pi": c("F59"), "beta_gap": c("H59"), "eta": c("F65"), "theta": c("I65"),
        "tau_cyc": fixed(params["tau"]["value"], "paper", "Mismo tau"),
    })
    return {
        "id": "fixed_er",
        "label": "Tipo de cambio fijo (hoja de Tanner)",
        "mode": "fixed",
        "notes": ("Variante de tipo de cambio fijo. Los componentes de shock de oferta e inflación "
                  "externa de la hoja violan la identidad Y=C+I+G+NX: se usa la forma derivada "
                  "(docs/decisions.md D-06). Las referencias solo usan shocks coherentes."),
        "params": params,
        "reference": [_ref_fixed("base", "R"), _ref_fixed("alt(i)", "T"), _ref_fixed("alt(ii)", "V")],
    }


def _ref_fixed(label: str, col: str) -> dict:
    c = lambda row: _book(F_FIXED)[S_FIXED][f"{col}{row}"].value
    return {
        "id": label, "source": f"{F_FIXED}!{S_FIXED}!columna {col}", "tolerance": 1e-9,
        "shocks": {"gp": c(4), "tp": c(5), "ss": c(8), "pi_ext_gap": c(9), "r_disc": c(12),
                   "efp": c(15), "ln_tt": c(20)},
        "expected": {"gap": c(56), "pi": c(65), "r": c(70), "q": c(86),
                     "rpx": c(74), "rpim": c(80),
                     "Y": c(93), "C": c(94), "I": c(95), "G": c(96), "X": c(98), "IM": c(99)},
    }


def preset_macronia() -> dict:
    c = lambda ref, t=None: cell(F_EXPANDED, S_EXPANDED, ref, t)
    params = _long_run_open(F_EXPANDED, S_EXPANDED)
    params.update({
        "K_Y": c("C16"), "pi_star": c("C31"), "pi_ext_bar": c("C54"),
        "sigma_cyc": c("I8", "one_minus"), "tau_cyc": c("K8"), "phi_Cr": c("P8"),
        "phi_Icyc": c("I14"), "phi_Ir": c("K14"), "g_cyc": c("I19"),
        "eta_x": c("F26"), "nu": c("I26"), "im_cyc": c("F32"), "eta_im": c("I32"),
        "beta_pi": c("F52"), "beta_gap": c("H52"), "beta_efp": c("K52"),
        "eta": c("F58"), "theta": c("I58"),
        "spread_0": c("F71"), "spread_gap": c("I71"), "spread_policy": c("K71"),
        "spread_efp": fixed(1.0, "sheet_formula",
                            f"{F_EXPANDED}!{S_EXPANDED}!W84 (coeficiente implícito de W19)"),
        "rho_smooth": default(0.0),
    })
    return {
        "id": "macronia_expanded",
        "label": "Macronia — modelo ampliado (hoja MAY2017)",
        "mode": "flexible",
        "notes": ("Modelo ampliado: acelerador, spread de crédito, consumo sensible al tipo de "
                  "interés, gasto público cíclico. El suavizado rho no existe en la hoja (0)."),
        "params": params,
        "reference": [_ref_macronia_base()],
        "accounts": accounts_macronia(),
    }


def accounts_macronia() -> dict:
    """Cuentas satélite y riesgo (etapa 11, D-30): saldos iniciales de las hojas Fiscal and CB,
    External Sector y Streamlined Dashboard, en proporción de Y^P (C13) o del PIB anterior en
    USD (C13/C61). Los valores se comprueban contra AccountsParams() en tests."""
    fcb, esd, sd = "Fiscal and CB Dashboard", "External Sector Dashboard", "Streamlined Dashboard"
    v = lambda sh, ref: _book(F_EXPANDED)[sh][ref].value
    y_p = v(S_EXPANDED, "C13")
    s_prev = v(S_EXPANDED, "C61")
    usd = y_p / s_prev
    def ratio(sh, ref, den, label):
        e = cell(F_EXPANDED, sh, ref)
        return {"value": e["value"] / den, "status": "transformed", "source": f"{e['source']} / {label}"}
    c = lambda sh, ref: cell(F_EXPANDED, sh, ref)
    return {
        "S_prev": c(S_EXPANDED, "C61"), "pi_ext_base": c(S_EXPANDED, "C54"),
        "r_ext_bar": c(S_EXPANDED, "C35"),
        "usd_rate_fix": fixed(1.0 if v(S_EXPANDED, "V159") == "YES" else 0.0, "excel",
                              f"{F_EXPANDED}!{S_EXPANDED}!V159 (YES = 1)"),
        "gov_debt_prev": ratio(fcb, "H15", y_p, "C13"),
        "fin_dom_share": c(fcb, "J45"), "fin_cb_share": c(fcb, "J46"),
        "base_currency": ratio(fcb, "H83", y_p, "C13"), "base_deposits": c(fcb, "H86"),
        "base_other": ratio(fcb, "J61", y_p, "C13"),
        "md_gap": c(fcb, "H89"), "md_pi": c(fcb, "H91"), "md_i": c(fcb, "H93"),
        "m2_mult": c(fcb, "J76"),
        "nir_prev": ratio(fcb, "H146", y_p, "C13"), "cb_gov_prev": ratio(fcb, "H148", y_p, "C13"),
        "ext_debt_prev": ratio(esd, "H68", usd, "(C13/C61)"),
        "transfers": ratio(esd, "J35", usd, "(C13/C61)"),
        "fdi": ratio(esd, "J43", usd, "(C13/C61)"), "equity": ratio(esd, "J44", usd, "(C13/C61)"),
        "niip_prev": ratio(esd, "H80", usd, "(C13/C61)"),
        "growth_lr": c(esd, "J76"),
        "amort_share": fixed(0.1, "sheet_formula", f"{F_EXPANDED}!{esd}!J89 (=0,1·J68)"),
        "st_debt_share": fixed(0.5, "sheet_formula", f"{F_EXPANDED}!{esd}!H92 (=0,5·H68)"),
        "var_sd_efp": c(sd, "N83"), "var_sd_tt": c(sd, "N100"), "var_mean_tt": c(sd, "N99"),
        "var_corr": c(sd, "N84"), "var_corr_b": c(sd, "P135"), "var_corr_c": c(sd, "R135"),
    }


def _ref_macronia_base() -> dict:
    c = lambda ref: _book(F_EXPANDED)[S_EXPANDED][ref].value
    return {
        "id": "base", "source": f"{F_EXPANDED}!{S_EXPANDED}!columna W", "tolerance": 1e-6,
        "shocks": {},
        "expected": {"gap": c("W67"), "pi": c("W74"), "r": c("W80"), "Y": c("W113"),
                     "C": c("W114"), "I": c("W115"), "G": c("W116"),
                     "X": c("W118"), "IM": c("W119")},
    }


PRESETS = (preset_paper_closed, preset_paper_open, preset_fixed_er, preset_macronia)


def build_all() -> dict[str, dict]:
    out = {}
    for fn in PRESETS:
        p = fn()
        if p["mode"] != "closed":
            apply_coherent_labor(p)
        p["schema_version"] = 1
        out[p["id"]] = p
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="comparar sin escribir")
    args = ap.parse_args(argv)
    presets = build_all()
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for pid, p in presets.items():
        path = OUT / f"{pid}.json"
        text = json.dumps(p, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")
            print(f"escrito {path.relative_to(ROOT)} ({len(p['params'])} parámetros)")
    if args.check:
        if stale:
            print("Desactualizados:", ", ".join(stale))
            return 1
        print("Calibraciones al día.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
