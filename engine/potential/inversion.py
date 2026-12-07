"""Vía B — inversión del modelo para un año (sección 5; docs/model_spec.md §6).

Con los datos observados de un periodo se despeja el gap por tres ecuaciones independientes:

  Phillips (26):  gap = η(π − π^e − θ·efp) + ss         [cerrada: θ = 0; fijo: π^e = π^EXT]
  Taylor   (25):  i = ρ·i_{t−1} + (1−ρ)[r̄ + π^e + β_π(π−π*) + β_gap·gap + β_efp·efp] + r^DISC
                  (con ρ = 0 es la ec. 25 del paper; con ρ > 0, A4 y D-16). No existe en modo fijo.
  IS       (24):  gap = C + I + G + NX evaluados con r = i − π observado (formas del modelo
                  ampliado si hay extensiones; D-13).

En cada caso Y^P = Y/(1 + gap). La dispersión entre las tres estimaciones sirve como
diagnóstico de la calibración: si el modelo y los datos fueran coherentes coincidirían.
"""
from __future__ import annotations

import statistics

from engine.model.params import Params, coeffs

OBS_KEYS = ("Y", "pi", "pi_e", "i", "efp", "ln_tt", "ss", "gp", "tp", "r_disc", "pi_ext",
            "i_prev", "dd_c", "dd_i")
ROUTE_LABELS = {"phillips": "Curva de Phillips (26)", "taylor": "Regla de Taylor (25)",
                "is": "Curva IS (24)"}


def _demand_gap_residual(p: Params, mode: str, o: dict, gap: float) -> float:
    """C + I + G + NX (en % de Y^P) − gap, con r = i − π observado."""
    c = coeffs(p)
    r = o["i"] - o["pi"]
    u = r - p.r_bar
    fp = o["gp"] - c.mpc * o["tp"]
    if mode == "closed":
        return c.mpc * (1 - p.tau_c) * gap + fp + p.phi_Ir * u - gap
    if mode == "fixed":
        q = o["pi_ext"] - o["pi"]                        # tipo nominal fijo: q = π^EXT − π
    else:
        q = o["efp"] - u                                 # paridad, D-04
    one_sp = 1.0 + p.spread_policy
    v = one_sp * u + p.spread_gap * gap + p.spread_efp * o["efp"]   # tasa de crédito (D-13)
    C = c.mpc * ((1 - p.tau_c) * gap - o["tp"]) + p.phi_Cr * v + o["dd_c"]
    I = p.phi_Icyc * gap + p.phi_Ir * v + o["dd_i"]
    G = p.g_cyc * gap + o["gp"]
    NX = c.eta_nx * q + c.eta_nx_t * o["ln_tt"] - p.im_cyc * gap
    return C + I + G + NX - gap


def _gap_phillips(p: Params, mode: str, o: dict) -> float:
    if mode == "closed":
        return p.eta * (o["pi"] - o["pi_e"]) + o["ss"]
    anchor = o["pi_ext"] if mode == "fixed" else o["pi_e"]
    return p.eta * (o["pi"] - anchor - p.theta * o["efp"]) + o["ss"]


def _gap_taylor(p: Params, mode: str, o: dict) -> float | None:
    if mode == "fixed" or p.beta_gap == 0:
        return None
    rho = p.rho_smooth
    efp = 0.0 if mode == "closed" else o["efp"]
    beta_efp = 0.0 if mode == "closed" else p.beta_efp
    target = (o["i"] - rho * o["i_prev"] - o["r_disc"]) / (1.0 - rho)
    return (target - p.r_bar - o["pi_e"] - p.beta_pi * (o["pi"] - p.pi_star)
            - beta_efp * efp) / p.beta_gap


def _gap_is(p: Params, mode: str, o: dict) -> float | None:
    f0 = _demand_gap_residual(p, mode, o, 0.0)
    f1 = _demand_gap_residual(p, mode, o, 1.0)
    slope = f1 - f0
    if slope == 0:
        return None
    return -f0 / slope


def invert_model(p: Params, mode: str, obs: dict) -> dict:
    """obs: Y y las variables observadas del periodo (fracciones decimales). Los que falten
    toman su valor de equilibrio: π^e = π*, π^EXT del preset, shocks = 0, i_{t−1} = r̄ + π*."""
    unknown = set(obs) - set(OBS_KEYS)
    if unknown:
        raise KeyError(f"Observaciones desconocidas: {sorted(unknown)}")
    if mode not in ("closed", "flexible", "fixed"):
        raise ValueError(f"Modo desconocido: {mode!r}")
    if "Y" not in obs or obs["Y"] is None or obs["Y"] <= 0:
        raise ValueError("Falta el PIB observado Y (> 0)")
    o = {"pi_e": p.pi_star, "pi_ext": p.pi_ext, "i_prev": p.r_bar + p.pi_star,
         "efp": 0.0, "ln_tt": 0.0, "ss": 0.0, "gp": 0.0, "tp": 0.0, "r_disc": 0.0,
         "dd_c": 0.0, "dd_i": 0.0}
    o.update({k: float(v) for k, v in obs.items() if v is not None})
    missing = [k for k in ("pi", "i") if k not in o]
    if missing:
        raise ValueError(f"Faltan observaciones: {missing}")
    estimates = {}
    notes = {}
    for key, fn in (("phillips", _gap_phillips), ("taylor", _gap_taylor), ("is", _gap_is)):
        g = fn(p, mode, o)
        if g is None:
            notes[key] = ("No aplicable: con tipo de cambio fijo no hay regla de Taylor."
                          if mode == "fixed" and key == "taylor"
                          else "No aplicable con esta calibración (coeficiente nulo).")
            estimates[key] = None
            continue
        estimates[key] = {"gap": g, "Y_P": o["Y"] / (1.0 + g), "label": ROUTE_LABELS[key]}
    valid = [e for e in estimates.values() if e is not None]
    gaps = [e["gap"] for e in valid]
    yps = [e["Y_P"] for e in valid]
    summary = {
        "n": len(valid),
        "gap_mean": statistics.fmean(gaps), "gap_median": statistics.median(gaps),
        "gap_range": max(gaps) - min(gaps),
        "gap_std": statistics.pstdev(gaps) if len(gaps) > 1 else 0.0,
        "Y_P_mean": statistics.fmean(yps), "Y_P_median": statistics.median(yps),
    }
    notices = []
    rng = summary["gap_range"]
    if rng > 0.02:
        notices.append({"code": "inversion_dispersion", "severity": "warning", "ref": "D-09",
                        "value": rng,
                        "message": "Las estimaciones del gap difieren en más de 2 puntos: la "
                                   "calibración no es coherente con los datos de este año "
                                   "(revisa η, β_gap, φ_Ir, las elasticidades externas o los "
                                   "shocks supuestos)."})
    elif rng > 0.005:
        notices.append({"code": "inversion_dispersion", "severity": "info", "ref": "D-09",
                        "value": rng,
                        "message": "Las estimaciones del gap difieren entre 0,5 y 2 puntos: "
                                   "coherencia moderada entre calibración y datos."})
    if len(valid) > 2:
        med = summary["gap_median"]
        far = max(valid, key=lambda e: abs(e["gap"] - med))
        summary["outlier"] = far["label"] if rng > 0.005 else None
    return {"route": "B", "mode": mode, "observed": o, "estimates": estimates, "notes": notes,
            "summary": summary, "Y_P": summary["Y_P_median"],
            "to_params": {"Y_P": summary["Y_P_median"]}, "notices": notices}
