"""Vía A — PIB potencial estructural: Y^P = Y^SS a partir de parámetros profundos
(ec. 40 en la economía cerrada; ec. 46 en la abierta). Ver docs/model_spec.md §4 y §6."""
from __future__ import annotations

import math

from engine.model.params import load_preset
from engine.model.steady_state import long_run_closed, long_run_open

OPEN_DEEP = ("A_N", "A_X", "P_X", "L", "alpha", "tau", "r_bar", "delta", "c_lr")
CLOSED_DEEP = ("A", "rho_time", "tau", "L", "delta", "alpha")
# parámetros que son tasas: se barren en un rango absoluto, no proporcional
_RATE_RANGE = {"r_bar": (0.0, 0.08), "rho_time": (0.005, 0.08), "delta": (0.02, 0.12),
               "tau": (0.05, 0.4), "alpha": (0.15, 0.6), "c_lr": (0.5, 0.8)}


def deep_params_from_preset(preset_id: str) -> tuple[str, dict]:
    """("open"|"closed", parámetros profundos) del preset."""
    pre = load_preset(preset_id)
    vals = {k: e["value"] for k, e in pre["params"].items()}
    if pre["mode"] == "closed":
        return "closed", {k: vals[k] for k in CLOSED_DEEP}
    deep = {k: vals[k] for k in OPEN_DEEP}
    deep["L_N"] = vals.get("L_N")
    deep["labor_mode"] = pre.get("labor_mode", "wage_equalization")
    return "open", deep


def _solve(economy: str, deep: dict) -> dict:
    if economy == "closed":
        return long_run_closed(**{k: deep[k] for k in CLOSED_DEEP})
    return long_run_open(**{k: deep[k] for k in OPEN_DEEP}, L_N=deep.get("L_N"),
                         labor_mode=deep.get("labor_mode", "wage_equalization"))


def structural_potential(economy: str, deep: dict, n_points: int = 21) -> dict:
    """Y^P estructural + barrido de Y^P frente a cada parámetro profundo + elasticidades."""
    if economy not in ("open", "closed"):
        raise ValueError(f"Economía desconocida: {economy!r}")
    base = _solve(economy, deep)
    names = CLOSED_DEEP if economy == "closed" else OPEN_DEEP
    sweeps, elasticities = {}, {}
    for name in names:
        v0 = deep[name]
        lo, hi = _RATE_RANGE.get(name, (0.5 * v0, 1.5 * v0))
        lo, hi = min(lo, v0), max(hi, v0)
        xs = [lo + (hi - lo) * k / (n_points - 1) for k in range(n_points)]
        ys = []
        for x in xs:
            try:
                ys.append(_solve(economy, {**deep, name: x})["Y"])
            except (ValueError, ZeroDivisionError, OverflowError):
                ys.append(None)
        sweeps[name] = {"values": xs, "Y": ys, "base": v0}
        # elasticidad d ln Y / d ln x por diferencia central (±0,1 %)
        if v0:
            h = 1e-3
            try:
                yu = _solve(economy, {**deep, name: v0 * (1 + h)})["Y"]
                yd = _solve(economy, {**deep, name: v0 * (1 - h)})["Y"]
                elasticities[name] = (math.log(yu) - math.log(yd)) / (2 * h)
            except (ValueError, ZeroDivisionError, OverflowError):
                elasticities[name] = None
    return {"route": "A", "economy": economy, "deep": deep, "Y_P": base["Y"],
            "long_run": base, "sweeps": sweeps, "elasticities": elasticities,
            "to_params": base["to_params"], "notices": base["notices"]}
