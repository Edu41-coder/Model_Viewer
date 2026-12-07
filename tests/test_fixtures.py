"""Los fixtures para la paridad JS están sincronizados con el motor Python y la CLI
valida sus entradas. Regenerar con: .venv/bin/python -m engine.cli fixtures"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from engine.cli import flatten
from engine.model.expanded import solve_open_expanded
from engine.model.params import Params, Shocks, load_preset
from engine.model.solver import solve

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"


@pytest.mark.parametrize("name", ["closed", "flexible", "fixed", "expanded"])
def test_solve_fixtures_in_sync(name):
    data = json.loads((FIX / f"golden_{name}.json").read_text(encoding="utf-8"))
    assert len(data["cases"]) >= 100
    for case in data["cases"]:
        p, s = Params(**case["params"]), Shocks.from_dict(case["shocks"])
        res = (solve_open_expanded(p, s, case["i_prev"]) if "i_prev" in case
               else solve(p, s, case["mode"]))
        got = flatten(res)
        exp = case["expected"]
        assert got["notices"] == exp["notices"], case["label"]
        assert set(got) == set(exp), case["label"]
        for k, v in exp.items():
            if k != "notices":
                assert got[k] == pytest.approx(v, rel=1e-12, abs=1e-14), (case["label"], k)


@pytest.mark.parametrize("bad", ["../calibrations/symbols", "symbols", "PAPER_OPEN", "x/y", "", 3])
def test_preset_id_validation(bad):
    with pytest.raises(KeyError):
        load_preset(bad)


def _cli(payload):
    out = subprocess.run([sys.executable, "-W", "ignore", "-m", "engine.cli", "solve"],
                         input=json.dumps(payload), capture_output=True, text=True, cwd=ROOT)
    return json.loads(out.stdout)


def test_cli_solve_ok_and_errors_do_not_leak_paths():
    ok = _cli({"preset": "paper_open", "shocks": {"ln_tt": -0.04}})
    assert ok["ok"] and round(100 * ok["result"]["gap"], 2) == -0.55
    bad = _cli({"preset": "../../etc/passwd"})
    assert not bad["ok"] and "/opt" not in bad["error"] and "Preset desconocido" in bad["error"]
    bad2 = _cli({"preset": "paper_open", "shocks": {"inventado": 1}})
    assert not bad2["ok"] and "Shocks desconocidos" in bad2["error"]
