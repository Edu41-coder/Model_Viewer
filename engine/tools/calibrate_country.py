"""Calibración de un país guardado para las secciones 1–4 (D-31, etapa 13.4).

    .venv/bin/python -m engine.tools.calibrate_country PER            escribe calibration.json
    .venv/bin/python -m engine.tools.calibrate_country PER --check    comprueba sin escribir
    .venv/bin/python -m engine.tools.calibrate_country PER --report   imprime los parámetros
    .venv/bin/python -m engine.tools.calibrate_country PER --remove   borra la calibración

Método: engine/countries/calibrate.py (el de Bolivia, D-25, generalizado). Bolivia conserva sus
textos propios (engine/tools/calibrate_bolivia.py).
"""
from __future__ import annotations

import argparse
import sys

from engine.countries import registry
from engine.countries.calibrate import calibrate_saved, calibration_text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.tools.calibrate_country")
    ap.add_argument("iso3")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--report", action="store_true")
    g.add_argument("--remove", action="store_true")
    a = ap.parse_args(argv)
    iso3 = a.iso3.upper()
    try:
        if a.remove:
            print("calibración borrada" if registry.delete_calibration(iso3) else "no había calibración")
            return 0
        preset = calibrate_saved(iso3, write=not (a.check or a.report))
    except (registry.CountryError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    path = registry.country_dir(iso3) / "calibration.json"
    if a.check:
        same = path.is_file() and path.read_text(encoding="utf-8") == calibration_text(preset)
        print(f"{iso3}/calibration.json:", "al día" if same else "DESACTUALIZADO")
        return 0 if same else 1
    if a.report:
        for k, e in preset["params"].items():
            print(f"{k:10s} {e['value']:>14.6g}  {e['status']:10s} {e['source'][:100]}")
        return 0
    print(f"escrito {path} (preset «{preset['id']}»: {preset['label']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
