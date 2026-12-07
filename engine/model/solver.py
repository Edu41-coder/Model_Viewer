"""Punto de entrada único: solve(params, shocks, mode)."""
from __future__ import annotations

from .closed import solve_closed
from .open_economy import solve_open_fixed, solve_open_flexible
from .params import Params, Shocks, load_preset, params_from_preset

SOLVERS = {
    "closed": solve_closed,
    "flexible": solve_open_flexible,
    "fixed": solve_open_fixed,
}


def solve(p: Params, s: Shocks | dict | None = None, mode: str = "flexible") -> dict:
    if not isinstance(s, Shocks):
        s = Shocks.from_dict(s)
    try:
        fn = SOLVERS[mode]
    except KeyError:
        raise ValueError(f"Modo desconocido {mode!r}; válidos: {sorted(SOLVERS)}") from None
    return fn(p, s)


def solve_preset(preset_id: str, shocks: dict | None = None, mode: str | None = None,
                 **overrides) -> dict:
    """Resuelve con un preset; mode por defecto = el del preset."""
    mode = mode or load_preset(preset_id)["mode"]
    return solve(params_from_preset(preset_id, **overrides), shocks, mode)
