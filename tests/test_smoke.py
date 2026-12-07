"""Etapa 0: comprueba que el entorno y el paquete engine se importan."""
import importlib


def test_engine_importable():
    assert importlib.import_module("engine") is not None


def test_dependencies():
    for mod in ("numpy", "scipy", "openpyxl", "reportlab", "statsmodels"):
        importlib.import_module(mod)
