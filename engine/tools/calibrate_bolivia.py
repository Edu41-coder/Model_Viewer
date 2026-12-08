"""Calibración del preset "bolivia" (storage/countries/BOL/calibration.json; antes
engine/calibrations/bolivia.json) — D-25. Método común: engine/countries/calibrate.py (D-31).

    .venv/bin/python -m engine.tools.calibrate_bolivia            escribe el JSON
    .venv/bin/python -m engine.tools.calibrate_bolivia --check    comprueba sin escribir
    .venv/bin/python -m engine.tools.calibrate_bolivia --report   imprime el informe

Principios (D-25):
  1. Largo plazo con DATOS: ratios medios de la demanda (WDI), α de PWT, δ de PWT, L observado.
  2. Y^P con el PIB POTENCIAL estimado (sección 5): mediana de HP, función de producción y
     Kalman sin Phillips en el último año observado.
  3. Corto plazo ESTIMADO por MCO con datos anuales 1991–2024 sobre las propias ecuaciones del
     modelo (gap = media de HP y función de producción), con restricciones de signo: si una
     estimación tiene el signo equivocado o t < 1, se usa el valor del paper y se documenta.
  4. Política monetaria: el BCB no ha seguido una regla de Taylor (tipo fijo 2011–2026), así que
     β_π, β_gap y β_efp son los del paper (supuesto) y π* es el ancla de medio plazo del WEO.
Todo queda en el campo "source" de cada parámetro, con coeficiente, error típico, t y muestra.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from engine.countries import registry
from engine.countries.calibrate import calibrate_country
from engine.potential.data import load_dataset

ROOT = Path(__file__).resolve().parents[2]
DATASET = "countries/BOL/anual"
EST = (1991, 2024)          # muestra de estimación (empleo desde 1991; demanda hasta 2024)
LR = (2010, 2024)           # medias de largo plazo (régimen de tipo fijo, economía actual)


def _P(value, status, source):
    return {"value": float(value), "status": status, "source": source}


# Textos propios de Bolivia (D-25); el método es el común de engine/countries/calibrate.py.
SPEC = {
    "id": "bolivia", "dataset": DATASET, "est": EST, "lr": LR, "r_sample": (2006, 2025),
    "legacy_report": True,          # D-32: sin la tabla de opciones de r̄ (JSON idéntico)
    "label": "Bolivia 2025 (calibración propia, D-25)",
    "notes": ("Calibración de Bolivia: largo plazo con datos (WDI, PWT 11.0), Y^P = potencial "
              "estimado (sección 5), corto plazo estimado por MCO 1991–2024 con restricciones "
              "de signo; los valores no estimables o rechazados son los del paper. "
              "Generado por engine/tools/calibrate_bolivia.py."),
    "pi_star": _P(0.05, "assumed", "Ancla de medio plazo: inflación del WEO (oct-2026) para "
                  "2031 = 5 %; el BCB no tiene meta formal"),
    "betas": {
        "beta_pi": _P(1.5, "paper", "Supuesto: el BCB no siguió una regla de Taylor (tipo fijo "
                      "2011–2026); valor del paper"),
        "beta_gap": _P(0.5, "paper", "Supuesto: valor del paper (ver beta_pi)"),
        "beta_efp": _P(1.0, "paper", "Supuesto: flotación sin intervención declarada por el BCB "
                       "desde el 29-jun-2026 (D-14); súbelo para representar más defensa"),
    },
    "paper_reasons": {
        "eta_x": " (exportaciones dominadas por gas y minerales, poco sensibles al tipo de "
                 "cambio real)",
        "phi_Ir": " (inversión pública dominante, crédito dirigido)",
    },
    "S_prev": _P(12.5, "assumed", "Tipo de cambio de referencia del régimen flexible "
                 "(≈ 12–13 Bs/USD, dic-2026); = S_nominal"),
}


def calibrate() -> tuple[dict, dict]:
    ds = load_dataset(DATASET)
    return calibrate_country(registry.read_country("BOL"), ds, SPEC)


def report_clean(rep: dict) -> dict:
    return json.loads(json.dumps(rep))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.tools.calibrate_bolivia")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args(argv)
    preset, rep = calibrate()
    text = json.dumps(preset, ensure_ascii=False, indent=1) + "\n"
    if a.report:
        for k, e in preset["params"].items():
            print(f"{k:10s} {e['value']:>14.6g}  {e['status']:10s} {e['source'][:110]}")
        print("ψ de estado estacionario:", round(rep["steady_state_psi"], 4),
              "| r̄ que haría ψ = dato:", round(rep["r_bar_for_data_psi"], 4))
    out = registry.country_dir("BOL") / "calibration.json"     # D-31: en el paquete BOL
    if a.check:
        same = out.is_file() and out.read_text(encoding="utf-8") == text
        print("BOL/calibration.json:", "al día" if same else "DESACTUALIZADO")
        return 0 if same else 1
    if not a.report:
        registry.write_calibration("BOL", text)
        print(f"escrito {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
