"""Configuración común de pytest.

D-31: los tests no dependen de los países que el usuario tenga guardados en storage/countries
(puede borrarlos, Bolivia incluida). Usan una copia temporal de la versión congelada de
tests/fixtures/countries, a la que apunta MV_COUNTRIES_DIR (engine/countries/registry.py).
"""
import os
import shutil
import tempfile
from pathlib import Path

FROZEN = Path(__file__).resolve().parent / "fixtures" / "countries"
_tmp = None


def pytest_configure(config):
    global _tmp
    _tmp = tempfile.mkdtemp(prefix="mv_countries_")
    root = Path(_tmp) / "countries"
    shutil.copytree(FROZEN, root)
    os.environ["MV_COUNTRIES_DIR"] = str(root)


def pytest_unconfigure(config):
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)
