"""Interfaz de línea de comandos del motor.

    .venv/bin/python -m engine.cli fixtures            genera tests/fixtures/golden_*.json
    .venv/bin/python -m engine.cli solve < req.json    resuelve una petición JSON (stdin → stdout)
    .venv/bin/python -m engine.cli presets             lista los presets disponibles
    .venv/bin/python -m engine.cli potential < req.json  PIB potencial (sección 5; ver
                                                       engine/potential/api.py)
    .venv/bin/python -m engine.cli export < req.json   Excel / PDF (etapa 10; ver engine/export/api.py)

Petición de `solve`: {"preset": id | null, "params": {...}, "shocks": {...},
                      "mode": "closed"|"flexible"|"fixed", "i_prev": float | null}
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

from engine.model import analysis as an
from engine.model.dynamic import shock_profile, simulate
from engine.model.expanded import solve_open_expanded
from engine.model.params import (CALIBRATIONS, Params, Shocks, load_preset, params_from_preset,
                                 preset_ids)
from engine.model.solver import solve
from engine.model.steady_state import long_run_closed, long_run_open

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
SCHEMA_VERSION = 1


# --------------------------------------------------------------------------- utilidades

def flatten(res: dict) -> dict:
    """Aplana un resultado a {clave: número} + lista ordenada de códigos de aviso."""
    out = {}
    for k, v in res.items():
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, (int, float)):
            out[k] = float(v)
        elif k in ("components", "demand", "coeffs") and isinstance(v, dict):
            for kk, vv in v.items():
                if isinstance(vv, (int, float)) and not isinstance(vv, bool):
                    out[f"{k}.{kk}"] = float(vv)
        elif k == "rel_prices":
            for a, d in v.items():
                for b, vv in d.items():
                    out[f"rel_prices.{a}.{b}"] = float(vv)
    out["notices"] = sorted(n["code"] for n in res.get("notices", []))
    return out


def _params_dict(p: Params) -> dict:
    return {k: v for k, v in p.__dict__.items() if v is not None}


def _shocks_dict(s: Shocks) -> dict:
    return {k: v for k, v in s.__dict__.items() if v != 0.0}


def _write(name: str, payload: dict) -> Path:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    path = FIXTURES / f"golden_{name}.json"
    payload = {"schema_version": SCHEMA_VERSION,
               "generator": "engine/cli.py fixtures", **payload}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------- generadores

def _rand_params(rng, mode, expanded=False) -> Params:
    from tests.test_identities import random_params
    p = random_params(rng, mode)
    if expanded:
        p = p.with_(phi_Cr=rng.uniform(-0.8, 0), phi_Icyc=rng.uniform(0, 0.5),
                    g_cyc=rng.uniform(-0.3, 0.3), spread_0=rng.uniform(0, 0.03),
                    spread_gap=rng.uniform(-0.2, 0.2), spread_policy=rng.uniform(-0.3, 0.5),
                    spread_efp=rng.uniform(0, 1.5), rho_smooth=rng.uniform(0, 0.95))
    return p


def _rand_shocks(rng, expanded=False) -> Shocks:
    from tests.test_identities import random_shocks
    s = random_shocks(rng)
    if expanded:
        s = Shocks(**{**s.__dict__, "dd_c": rng.uniform(-0.03, 0.03),
                      "dd_i": rng.uniform(-0.03, 0.03)})
    return s


def fixtures_solve(n: int = 120) -> list[Path]:
    paths = []
    for mode, seed in (("closed", 101), ("flexible", 102), ("fixed", 103)):
        rng = np.random.default_rng(seed)
        cases = []
        # presets con sus escenarios de referencia
        for pid in ("paper_closed", "paper_open", "fixed_er", "macronia_expanded"):
            pre = load_preset(pid)
            if pre["mode"] != mode and not (mode == "flexible" and pid == "macronia_expanded"):
                continue
            p = params_from_preset(pid)
            refs = pre["reference"]
            scen = refs[0]["scenarios"] if "scenarios" in refs[0] else refs
            for sc in scen:
                s = Shocks.from_dict(sc["shocks"])
                cases.append({"label": f"{pid}:{sc['id']}", "params": _params_dict(p),
                              "shocks": _shocks_dict(s), "mode": mode,
                              "expected": flatten(solve(p, s, mode))})
        for k in range(n):
            p, s = _rand_params(rng, mode), _rand_shocks(rng)
            cases.append({"label": f"random:{k}", "params": _params_dict(p),
                          "shocks": _shocks_dict(s), "mode": mode,
                          "expected": flatten(solve(p, s, mode))})
        if mode == "flexible":                               # cuenta de capital (D-30)
            rk = np.random.default_rng(107)
            for k in range(30):
                p = _rand_params(rk, mode)
                s = Shocks(**{**_rand_shocks(rk).__dict__, "ka": rk.uniform(-0.03, 0.03)})
                cases.append({"label": f"ka:{k}", "params": _params_dict(p),
                              "shocks": _shocks_dict(s), "mode": mode,
                              "expected": flatten(solve(p, s, mode))})
        paths.append(_write(mode, {"kind": "solve", "cases": cases}))
    # modelo ampliado con suavizado e i_prev
    rng = np.random.default_rng(104)
    cases = []
    for k in range(n):
        p, s = _rand_params(rng, "flexible", True), _rand_shocks(rng, True)
        i_prev = float(rng.uniform(-0.02, 0.15))
        cases.append({"label": f"random:{k}", "params": _params_dict(p), "shocks": _shocks_dict(s),
                      "mode": "flexible", "i_prev": i_prev,
                      "expected": flatten(solve_open_expanded(p, s, i_prev))})
    rk = np.random.default_rng(108)                          # con cuenta de capital (D-30)
    for k in range(30):
        p = _rand_params(rk, "flexible", True)
        s = Shocks(**{**_rand_shocks(rk, True).__dict__, "ka": rk.uniform(-0.03, 0.03)})
        i_prev = float(rk.uniform(-0.02, 0.15))
        cases.append({"label": f"ka:{k}", "params": _params_dict(p), "shocks": _shocks_dict(s),
                      "mode": "flexible", "i_prev": i_prev,
                      "expected": flatten(solve_open_expanded(p, s, i_prev))})
    paths.append(_write("expanded", {"kind": "solve_expanded", "cases": cases}))
    return paths


def fixtures_analysis() -> list[Path]:
    cases = []
    grid = an.linspace(-0.05, 0.05, 11)
    rng = np.random.default_rng(105)
    specs = [("paper_closed", "closed"), ("paper_open", "flexible"), ("fixed_er", "fixed"),
             ("macronia_expanded", "flexible")]
    for pid, mode in specs:
        p = params_from_preset(pid)
        for k in range(5):
            s = _rand_shocks(rng, expanded=(pid == "macronia_expanded"))
            if mode == "closed":
                s = Shocks(gp=s.gp, tp=s.tp, ss=s.ss, pie_gap=s.pie_gap, r_disc=s.r_disc)
            eq = solve(p, s, mode)
            cases.append({
                "label": f"{pid}:{k}", "params": _params_dict(p), "shocks": _shocks_dict(s),
                "mode": mode,
                "is_rr": an.is_rr_curves(p, s, mode, grid),
                "phillips": an.phillips_curve(p, s, mode, grid),
                "taylor": an.taylor_curve(p, s, eq["gap"], an.linspace(0.0, 0.08, 9)),
                "nx_q": an.nx_q_line(p, s, eq["gap"], an.linspace(-0.06, 0.06, 7)),
                "multipliers": an.multipliers(p, mode),
            })
    p = params_from_preset("paper_open")
    eml = an.eml_map(p, an.linspace(0.1, 2.0, 5), an.linspace(0.0, 1.0, 5))
    for c in cases:
        c["is_rr"].pop("labels", None)
    return [_write("analysis", {"kind": "analysis", "cases": cases,
                                "eml_map": {"params": _params_dict(p), **eml}})]


def fixtures_dynamic() -> list[Path]:
    cases = []
    T = 16
    for pid, rho, kw in (("paper_open", 0.0, {}), ("paper_open", 0.5, {"eta": 2.0}),
                         ("macronia_expanded", 0.7, {}), ("paper_open", 0.7, {})):
        p = params_from_preset(pid, rho_smooth=rho, **kw)
        paths = {"ln_tt": shock_profile("ar1", -0.04, T, persistence=0.6),
                 "efp": shock_profile("temporary", 0.02, T, start=3, duration=4),
                 "r_disc": shock_profile("impulse", -0.01, T, start=6)}
        sim = simulate(p, paths, T)
        cases.append({"label": f"{pid}:rho={rho}", "params": _params_dict(p), "T": T,
                      "paths": paths, "series": sim["series"],
                      "notices": sorted(n["code"] for n in sim["notices"])})
    profiles = {f"{k}": shock_profile(k, 0.01, 8, start=2, persistence=0.5, duration=3)
                for k in ("impulse", "temporary", "permanent", "ar1")}
    return [_write("dynamic", {"kind": "dynamic", "cases": cases, "profiles": profiles})]


def fixtures_steady_state() -> list[Path]:
    cases = []
    rng = np.random.default_rng(106)
    for k in range(40):
        deep = {"A_N": rng.uniform(0.05, 10), "A_X": rng.uniform(0.05, 10),
                "P_X": rng.uniform(0.5, 2), "L": rng.uniform(10, 300),
                "alpha": rng.uniform(0.2, 0.5), "tau": rng.uniform(0.05, 0.35),
                "r_bar": rng.uniform(0.0, 0.06), "delta": rng.uniform(0.02, 0.1),
                "c_lr": rng.uniform(0.5, 0.75)}
        mode = "wage_equalization" if k % 2 == 0 else "exogenous"
        L_N = deep["L"] * rng.uniform(0.5, 0.97) if mode == "exogenous" else None
        lr = long_run_open(**deep, L_N=L_N, labor_mode=mode)
        cases.append({"kind": "open", "inputs": {**deep, "L_N": L_N, "labor_mode": mode},
                      "expected": {k2: v for k2, v in lr.items()
                                   if isinstance(v, float)},
                      "notices": sorted(n["code"] for n in lr["notices"])})
    for k in range(10):
        inp = {"A": rng.uniform(0.05, 1), "rho_time": rng.uniform(0.005, 0.06),
               "tau": rng.uniform(0.05, 0.35), "L": rng.uniform(10, 300),
               "delta": rng.uniform(0.02, 0.1), "alpha": rng.uniform(0.2, 0.5)}
        lr = long_run_closed(**inp)
        cases.append({"kind": "closed", "inputs": inp,
                      "expected": {k2: v for k2, v in lr.items() if isinstance(v, float)},
                      "notices": []})
    return [_write("steady_state", {"kind": "steady_state", "cases": cases})]


def cmd_fixtures(_args) -> int:
    # D-31: los fixtures usan la copia congelada de los países (el preset "bolivia" existe
    # aunque el usuario haya borrado Bolivia en la interfaz)
    os.environ.setdefault("MV_COUNTRIES_DIR", str(ROOT / "tests" / "fixtures" / "countries"))
    paths = (fixtures_solve() + fixtures_analysis() + fixtures_dynamic() + fixtures_steady_state()
             + fixtures_accounts())
    for p in paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        print(f"escrito {p.relative_to(ROOT)} ({len(data['cases'])} casos)")
    return 0


def _flat_nested(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flat_nested(v, f"{prefix}{k}."))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                out.update(_flat_nested(x, f"{prefix}{k}.{i}."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[f"{prefix}{k}"] = float(v)
    return out


def fixtures_accounts() -> list[Path]:
    """Cuentas satélite y métricas de riesgo (etapa 11, D-30)."""
    from dataclasses import fields
    from engine.model.accounts import AccountsParams, accounts_from_preset, risk_metrics, scenario_accounts
    rng = np.random.default_rng(109)
    cases = []
    defaults = AccountsParams()
    for pid in ("macronia_expanded", "paper_open", "bolivia", "macronia_expanded", "paper_open"):
        p = params_from_preset(pid)
        pre = load_preset(pid)
        for k in range(6):
            A = accounts_from_preset(pre) if k == 0 else AccountsParams(**{
                f.name: getattr(defaults, f.name) * float(rng.uniform(0.6, 1.4)) for f in fields(defaults)})
            scen = []
            for j in range(3):
                s = _rand_shocks(rng, pid == "macronia_expanded")
                extra = {n: float(rng.uniform(-0.02, 0.02)) for n in ("px_dev", "pim_dev", "r_ext_dev", "rp_dev")}
                extra["fx_res"] = float(rng.uniform(-0.01, 0.01))
                extra["ka"] = float(rng.uniform(-0.02, 0.02)) if j else 0.0
                scen.append(Shocks(**{**s.__dict__, **extra}))
            solver = lambda p_, s_: solve(p_, s_, "flexible")
            results = [solver(p, s) for s in scen]
            acc = scenario_accounts(p, scen, results, A, solver)
            risk = [risk_metrics(p, r, A, solver) for r in results]
            cases.append({"label": f"{pid}:{k}", "params": _params_dict(p), "accounts": A.__dict__,
                          "scenarios": [_shocks_dict(s) for s in scen],
                          "expected": [{**_flat_nested(a), **{f"risk.{kk}": vv for kk, vv in _flat_nested(r).items()}}
                                       for a, r in zip(acc, risk)]})
    return [_write("accounts", {"kind": "accounts", "cases": cases})]


# --------------------------------------------------------------------------- solve / presets

def _jsonable(obj):
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj


def cmd_solve(_args) -> int:
    try:
        req = json.load(sys.stdin)
        mode = req.get("mode")
        if req.get("preset"):
            p = params_from_preset(req["preset"], **req.get("params", {}))
            mode = mode or load_preset(req["preset"])["mode"]
        else:
            p = Params(**req.get("params", {}))
        s = Shocks.from_dict(req.get("shocks"))
        if req.get("i_prev") is not None and mode == "flexible":
            res = solve_open_expanded(p, s, float(req["i_prev"]))
        else:
            res = solve(p, s, mode or "flexible")
        json.dump({"ok": True, "result": _jsonable(res)}, sys.stdout, ensure_ascii=False)
        return 0
    except Exception as exc:  # la petición viene de PHP: responder siempre JSON
        json.dump({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, sys.stdout,
                  ensure_ascii=False)
        return 1


def cmd_potential(_args) -> int:
    """Sección 5, bajo demanda (web/api/potential.php). Responde siempre JSON."""
    from engine.potential.api import run
    try:
        req = json.load(sys.stdin)
        if not isinstance(req, dict):
            raise ValueError("La petición debe ser un objeto JSON")
        json.dump({"ok": True, "result": run(req)}, sys.stdout, ensure_ascii=False,
                  allow_nan=False)
        return 0
    except Exception as exc:  # la petición viene de PHP: responder siempre JSON
        json.dump({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, sys.stdout,
                  ensure_ascii=False)
        return 1


def cmd_countries(_args) -> int:
    """Paquetes de país (D-31, web/api/countries.php). Responde siempre JSON."""
    from engine.countries.api import ApiError, run
    from engine.countries.registry import CountryError
    try:
        req = json.load(sys.stdin)
        json.dump({"ok": True, "result": run(req)}, sys.stdout, ensure_ascii=False,
                  allow_nan=False)
        return 0
    except (ApiError, CountryError, KeyError, ValueError) as exc:
        # errores explicables al usuario (los mensajes están en español)
        msg = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
        json.dump({"ok": False, "error": str(msg)}, sys.stdout, ensure_ascii=False)
        return 1
    except Exception as exc:  # la petición viene de PHP: responder siempre JSON
        json.dump({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, sys.stdout,
                  ensure_ascii=False)
        return 1


def cmd_export(_args) -> int:
    """Exportaciones (etapa 10): Excel, PDF de un gráfico e informe PDF. Responde siempre JSON."""
    from engine.export.api import run
    from engine.export.common import ExportError
    try:
        req = json.load(sys.stdin)
        json.dump({"ok": True, **run(req)}, sys.stdout, ensure_ascii=False)
        return 0
    except ExportError as exc:
        json.dump({"ok": False, "error": str(exc)}, sys.stdout, ensure_ascii=False)
        return 1
    except Exception as exc:  # la petición viene de PHP: responder siempre JSON
        json.dump({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, sys.stdout,
                  ensure_ascii=False)
        return 1


def cmd_presets(_args) -> int:
    out = []
    for pid in preset_ids():
        d = load_preset(pid)
        out.append({"id": d["id"], "label": d["label"], "mode": d["mode"]})
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.cli", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fixtures").set_defaults(fn=cmd_fixtures)
    sub.add_parser("solve").set_defaults(fn=cmd_solve)
    sub.add_parser("countries").set_defaults(fn=cmd_countries)
    sub.add_parser("presets").set_defaults(fn=cmd_presets)
    sub.add_parser("potential").set_defaults(fn=cmd_potential)
    sub.add_parser("export").set_defaults(fn=cmd_export)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
