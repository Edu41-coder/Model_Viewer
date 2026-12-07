"""Etapa 1 — punto de control: los presets JSON coinciden con las celdas de los Excel.

Cada parámetro con origen Excel se vuelve a leer de forma independiente desde la
referencia "fichero!hoja!celda" guardada en el JSON.
"""
import json
import math
import re
import warnings
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[1]
CAL = ROOT / "engine" / "calibrations"
PRESET_IDS = ["paper_closed", "paper_open", "fixed_er", "macronia_expanded"]
SRC_RE = re.compile(r"^(?P<file>[^!]+\.xlsx)!(?P<sheet>[^!]+)!(?P<cell>[A-Z]+\d+)(?P<t> \(1 - celda\))?$")

_wb_cache = {}


def _excel_value(file, sheet, ref):
    if file not in _wb_cache:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _wb_cache[file] = openpyxl.load_workbook(ROOT / "data" / file, data_only=True, read_only=True)
    return _wb_cache[file][sheet][ref].value


def load(pid):
    return json.loads((CAL / f"{pid}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("pid", PRESET_IDS)
def test_preset_schema(pid):
    p = load(pid)
    assert p["id"] == pid
    assert p["mode"] in {"closed", "flexible", "fixed"}
    for name, entry in p["params"].items():
        assert set(entry) == {"value", "status", "source"}, name
        assert math.isfinite(entry["value"]), name
        assert entry["status"] in {"excel", "excel_derived", "transformed",
                                   "reconstructed", "paper", "default", "coherent",
                                   "sheet_formula"}, name


@pytest.mark.parametrize("pid", PRESET_IDS)
def test_excel_values_match_cells(pid):
    p = load(pid)
    checked = 0
    entries = list(p["params"].items()) + list(p.get("sheet_long_run", {}).items())
    for name, entry in entries:
        if entry["status"] not in {"excel", "excel_derived", "transformed"}:
            continue
        m = SRC_RE.match(entry["source"])
        assert m, f"{name}: origen ilegible {entry['source']!r}"
        raw = _excel_value(m["file"], m["sheet"], m["cell"])
        expected = 1.0 - raw if m["t"] else raw
        assert entry["value"] == pytest.approx(expected, rel=0, abs=1e-12), name
        checked += 1
    assert checked > 0


@pytest.mark.parametrize("pid", ["paper_open", "fixed_er", "macronia_expanded"])
def test_open_long_run_identities(pid):
    v = {k: e["value"] for k, e in load(pid)["params"].items()}
    assert v["r_bar"] == pytest.approx(v["r_ext_bar"] + v["rp_bar"], abs=1e-12)
    assert v["nx"] == pytest.approx(1 - v["c_lr"] - v["psi"] - v["gamma"], abs=1e-12)
    assert v["im"] == pytest.approx(v["x"] - v["nx"], abs=1e-12)
    assert v["psi"] == pytest.approx(v["delta"] * v["K_SS"] / v["Y_P"], abs=1e-9)
    assert v["gamma"] == pytest.approx(v["tau"], abs=1e-12)  # presupuesto equilibrado (p. 34)


def test_closed_long_run_identities():
    v = {k: e["value"] for k, e in load("paper_closed")["params"].items()}
    assert v["c_lr"] == pytest.approx(1 - v["psi"] - v["tau"], abs=1e-12)          # ec. (42)
    assert v["psi"] == pytest.approx(v["delta"] * v["K_SS"] / v["Y_P"], abs=1e-12)  # ec. (41)


def test_json_up_to_date():
    from engine.tools.extract_calibration import main
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert main(["--check"]) == 0


def test_reconstructed_only_where_documented():
    """Solo paper_open lleva valores reconstruidos, y son exactamente estos cuatro."""
    for pid in PRESET_IDS:
        rec = {k for k, e in load(pid)["params"].items() if e["status"] == "reconstructed"}
        assert rec == ({"eta_x", "eta_im", "im_cyc", "theta"} if pid == "paper_open" else set())


def test_symbols_cover_all_params():
    symbols = json.loads((CAL / "symbols.json").read_text(encoding="utf-8"))
    names = set(symbols["params"])
    for pid in PRESET_IDS:
        missing = set(load(pid)["params"]) - names
        assert not missing, f"{pid}: faltan símbolos para {sorted(missing)}"


@pytest.mark.parametrize("pid", ["paper_open", "fixed_er", "macronia_expanded"])
def test_coherent_labor_calibration(pid):
    """D-17: la calibración coherente iguala salarios y conserva Y^P, x, ψ y K/Y."""
    from engine.model.steady_state import open_steady_state
    p = load(pid)
    assert p["labor_mode"] == "wage_equalization"
    assert set(p["sheet_long_run"]) == {"A_N", "A_X", "L_N"}
    v = {k: e["value"] for k, e in p["params"].items()}
    ss = open_steady_state(v["A_N"], v["A_X"], v["P_X"], v["L"], v["alpha"],
                           v["tau"], v["r_bar"], v["delta"], L_N=v["L_N"])
    assert ss.Y == pytest.approx(v["Y_P"], rel=1e-10)
    assert ss.x == pytest.approx(v["x"], rel=1e-10)
    assert ss.psi == pytest.approx(v["psi"], rel=1e-10)
    assert ss.K == pytest.approx(v["K_SS"], rel=1e-10)
    assert ss.wage_X == pytest.approx(ss.wage_N, rel=1e-10)
    # y el modo de igualación salarial (L_N endógeno) devuelve la misma asignación
    ss_eq = open_steady_state(v["A_N"], v["A_X"], v["P_X"], v["L"], v["alpha"],
                              v["tau"], v["r_bar"], v["delta"])
    assert ss_eq.L_N == pytest.approx(v["L_N"], rel=1e-10)


@pytest.mark.parametrize("pid", ["paper_open", "fixed_er", "macronia_expanded"])
def test_sheet_long_run_reproduces_sheet(pid):
    """Con los valores originales de la hoja (L_N exógeno) se reproducen K y Y de la hoja."""
    from engine.model.steady_state import open_steady_state
    p = load(pid)
    v = {k: e["value"] for k, e in p["params"].items()}
    v.update({k: e["value"] for k, e in p["sheet_long_run"].items()})
    ss = open_steady_state(v["A_N"], v["A_X"], v["P_X"], v["L"], v["alpha"],
                           v["tau"], v["r_bar"], v["delta"], L_N=v["L_N"])
    assert ss.Y == pytest.approx(v["Y_P"], rel=1e-10)
    assert ss.K == pytest.approx(v["K_SS"], rel=1e-10)
    assert ss.wage_X / ss.wage_N > 1.5   # la incoherencia documentada en D-17


def test_closed_steady_state_reproduces_sheet():
    from engine.model.steady_state import closed_steady_state
    v = {k: e["value"] for k, e in load("paper_closed")["params"].items()}
    ss = closed_steady_state(v["A"], v["rho_time"], v["tau"], v["L"], v["delta"], v["alpha"])
    assert ss.Y == pytest.approx(v["Y_P"], rel=1e-12)
    assert ss.K == pytest.approx(v["K_SS"], rel=1e-12)
    assert ss.psi == pytest.approx(v["psi"], rel=1e-12)
    assert ss.c_lr == pytest.approx(v["c_lr"], rel=1e-12)
