"""Simulación dinámica (sección 4): encadena equilibrios con la tasa nominal del periodo
anterior (suavizado ρ, ec. A4–A6). Ver docs/model_spec.md §5."""
from __future__ import annotations

from .expanded import solve_open_expanded, steady_state_nominal_rate
from .params import Params, Shocks
from .solver import solve

SERIES = ("gap", "pi", "r", "i", "q", "q_index", "nx_ratio", "rpx", "rpim",
          "Y", "C", "I", "G", "X", "IM")


def shock_profile(kind: str, size: float, T: int, start: int = 1,
                  persistence: float = 0.5, duration: int = 1) -> list[float]:
    """Trayectoria de un shock para t = 0..T−1 (t = 0 es el estado inicial, sin shock).

    kind: "impulse" (un periodo), "temporary" (`duration` periodos), "permanent"
          (desde `start`), "ar1" (decae con `persistence`)."""
    out = [0.0] * T
    for t in range(start, T):
        k = t - start
        if kind == "impulse":
            out[t] = size if k == 0 else 0.0
        elif kind == "temporary":
            out[t] = size if k < duration else 0.0
        elif kind == "permanent":
            out[t] = size
        elif kind == "ar1":
            out[t] = size * persistence ** k
        else:
            raise ValueError(f"Perfil de shock desconocido: {kind!r}")
    return out


def simulate(p: Params, shock_paths: dict[str, list[float]], T: int,
             mode: str = "flexible", i0: float | None = None) -> dict:
    """Simula T periodos. shock_paths: nombre del shock → lista de T valores.
    i0 = tasa nominal del periodo previo a t = 0 (por defecto, la de estado estacionario).

    En modo flexible se usa el modelo ampliado (contiene al del paper). En modos sin regla
    de Taylor (cerrado sin suavizado, fijo) cada periodo es estático."""
    for name, path in shock_paths.items():
        if len(path) != T:
            raise ValueError(f"La trayectoria de {name!r} tiene {len(path)} valores; se esperan {T}")
    i_prev = steady_state_nominal_rate(p) if i0 is None else i0
    periods = []
    for t in range(T):
        s = Shocks.from_dict({k: v[t] for k, v in shock_paths.items()})
        if mode == "flexible":
            res = solve_open_expanded(p, s, i_prev=i_prev)
        else:
            if p.rho_smooth:
                raise ValueError("El suavizado ρ solo está definido con regla de Taylor "
                                 "y tipo de cambio flexible")
            res = solve(p, s, mode)
        periods.append(res)
        i_prev = res["i"]
    series = {k: [r[k] for r in periods if k in r] for k in SERIES}
    series = {k: v for k, v in series.items() if len(v) == T}
    notices = {}
    for t, r in enumerate(periods):
        for n in r["notices"]:
            notices.setdefault(n["code"], {**n, "periods": []})["periods"].append(t)
    return {"T": T, "mode": mode, "series": series,
            "components": {k: [r["components"].get(k, 0.0) for r in periods]
                           for k in periods[0]["components"]},
            "demand": {k: [r["demand"][k] for r in periods] for k in periods[0]["demand"]},
            "notices": list(notices.values()),
            "periods": periods}
