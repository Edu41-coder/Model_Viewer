"""Economía abierta (Parte IV): tipo de cambio flexible (ec. 15–35) y fijo (D-06).

Ver docs/model_spec.md §2 y §3. Correcciones aplicadas: D-02, D-03, D-10, D-15.
"""
from __future__ import annotations

from .checks import eml_value, fixed_checks, open_checks
from .params import EXTENSION_PARAMS, Coeffs, Params, Shocks, coeffs, require_no_extensions


def _external_block(p: Params, c: Coeffs, s: Shocks, gap: float, r: float, q: float,
                    efp: float, ln_tt: float, fp: float) -> dict:
    """Precios relativos, comercio, niveles y descomposición por demanda (común a ambos modos)."""
    rpx = q + (1 - p.nu) * ln_tt                              # (22')
    rpim = q - p.nu * ln_tt                                   # (23')
    demand = {                                                # Fig. 6, % de Y^P
        "C": c.mpc * ((1 - p.tau_c) * gap - s.tp),
        "I": p.phi_Ir * (r - p.r_bar),
        "G": s.gp,
        "X": p.eta_x * rpx,                                   # (16)
        "IM": p.im_cyc * gap + p.eta_im * rpim,               # (18), D-03
    }
    demand["NX"] = demand["X"] - demand["IM"]
    levels = {
        "Y": p.Y_P * (1 + gap),
        "C": p.Y_P * (p.c_lr + demand["C"]),
        "I": p.Y_P * (p.psi + demand["I"]),
        "G": p.Y_P * (p.gamma + demand["G"]),
        "X": p.Y_P * (p.x + demand["X"]),
        "IM": p.Y_P * (p.im + demand["IM"]),
    }
    levels["NX"] = levels["X"] - levels["IM"]
    nx_ratio = p.x - p.im + c.eta_nx * q + c.eta_nx_t * ln_tt - p.im_cyc * gap   # (30)
    return {
        "q": q, "q_index": 100.0 * (1.0 + q), "rpx": rpx, "rpim": rpim,
        "nx_ratio": nx_ratio, "nx_baseline": p.x - p.im, "nx_gap": nx_ratio - (p.x - p.im),
        "efp": efp, "ln_tt": ln_tt,
        # descomposición de precios relativos en factores domésticos y externos (22', 23')
        "rel_prices": {
            "rpx": {"domestic": p.r_bar - r, "efp": efp, "tt": (1 - p.nu) * ln_tt},
            "rpim": {"domestic": p.r_bar - r, "efp": efp, "tt": -p.nu * ln_tt},
        },
        **levels,
        "demand": demand,
    }


def uses_extensions(p: Params, s: Shocks) -> bool:
    return any(getattr(p, n) != 0.0 for n in EXTENSION_PARAMS) or bool(s.dd_c or s.dd_i)


def nx_efp_slope(p: Params, solver) -> float:
    """∂nx/∂efp: respuesta total de las exportaciones netas (% de Y^P) a efp, con el gap y la
    tasa de equilibrio ajustándose. Es la celda J125 de la hoja ampliada; el modelo es lineal,
    así que la diferencia entre efp = 1 y efp = 0 es exacta."""
    return solver(p, Shocks(efp=1.0))["nx_ratio"] - solver(p, Shocks())["nx_ratio"]


KA_EFP_WARN = 0.10       # aviso si el efp equivalente a ka supera 10 p.p. (D-30)


def with_capital_account(p: Params, s: Shocks, solver) -> dict:
    """Shock de cuenta de capital (hoja ampliada W22; D-30). Con tipo flexible y sin variación
    de reservas, un flujo ka de la cuenta financiera exige ΔNX = −ka: se traduce en el efp
    que lo produce, efp_ka = −ka / (∂nx/∂efp)  (W19 = W20 + W21 − W22·J127, J127 = 1/J125)."""
    from dataclasses import replace
    from .params import Notice
    slope = nx_efp_slope(p, solver)
    extra = []
    if abs(slope) < 1e-12:
        efp_ka = 0.0
        extra.append(Notice("ka_no_effect", "Las exportaciones netas no responden a efp "
                            "(∂nx/∂efp = 0): el shock de cuenta de capital no se puede trasladar "
                            "al tipo de cambio y se ignora.", slope, severity="error", ref="D-30").to_dict())
    else:
        efp_ka = -s.ka / slope
        if abs(efp_ka) > KA_EFP_WARN:
            extra.append(Notice("ka_large_efp", f"El flujo de capitales ka = {s.ka:.2%} exige un efp "
                                f"de {efp_ka:.1%} para que NX cambie en −ka: las exportaciones netas "
                                f"apenas responden al tipo de cambio (∂nx/∂efp = {slope:.3f}).",
                                efp_ka, ref="D-30").to_dict())
    res = solver(p, replace(s, ka=0.0, efp=s.efp + efp_ka))
    res["ka"] = s.ka
    res["efp_ka"] = efp_ka
    res["coeffs"]["nx_efp"] = slope
    res["notices"] = res["notices"] + extra
    return res


def solve_open_flexible(p: Params, s: Shocks) -> dict:
    """Modelo del paper (§2). Si hay extensiones activas, delega en el modelo ampliado."""
    if s.ka:
        return with_capital_account(p, s, solve_open_flexible)
    if uses_extensions(p, s):
        from .expanded import solve_open_expanded
        return solve_open_expanded(p, s)
    c = coeffs(p)
    efp, ln_tt = s.efp_total, s.ln_tt_total
    fp = s.gp - c.mpc * s.tp
    den = c.k / c.D - c.b_RRgap                               # (29), con k de D-15

    comp = {                                                  # Fig. 4, componentes (a)–(f)
        "expectations": c.b_RRpi * s.pie_gap / den,
        "supply": -c.b_RRss * s.ss / den,
        "fiscal": (fp / c.D) / den,
        "monetary": s.r_disc / den,
        "efp_domestic": c.b_RRefp * efp / den,                # canal de la regla de política
        "efp_exchange": (c.eta_nx / c.D) * efp / den,         # canal cambiario (expansivo)
        "terms_of_trade": (c.eta_nx_t * ln_tt / c.D) / den,
    }
    gap = sum(comp.values())                                  # (29)

    pi_e = p.pi_star + s.pie_gap
    pi = pi_e + (gap - s.ss) / p.eta + p.theta * efp          # (26)
    r = (p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * gap - c.b_RRss * s.ss
         + c.b_RRefp * efp + s.r_disc)                        # (27)
    i = r + pi
    q = efp + p.r_bar - r                                     # paridad, D-04

    out = {
        "mode": "flexible",
        "gap": gap, "pi": pi, "pi_e": pi_e, "r": r, "i": i,
        **_external_block(p, c, s, gap, r, q, efp, ln_tt, fp),
        "components": comp,
        "coeffs": {"den": den, "fp": fp, "eml": eml_value(c, p, den), **c.__dict__},
        "notices": [n.to_dict() for n in open_checks(p, c, den)],
    }
    return out


def solve_open_fixed(p: Params, s: Shocks) -> dict:
    """Tipo de cambio nominal fijo (D-06). β_π, β_gap, β_efp y r_disc no intervienen."""
    require_no_extensions(p, s)
    c = coeffs(p)
    efp, ln_tt = s.efp_total, s.ln_tt_total
    fp = s.gp - c.mpc * s.tp
    slope = (p.phi_Ir + c.eta_nx) / p.eta
    den_f = c.k + slope

    comp = {
        "supply": slope * s.ss / den_f,
        "fiscal": fp / den_f,
        "efp": (p.phi_Ir * (1 - p.theta) - c.eta_nx * p.theta) * efp / den_f,
        "terms_of_trade": c.eta_nx_t * ln_tt / den_f,
    }
    gap = sum(comp.values())

    pi_ext = p.pi_ext + s.pi_ext_gap
    pi = pi_ext + (gap - s.ss) / p.eta + p.theta * efp        # Phillips anclada en π^EXT
    i = p.r_bar + pi_ext + efp                                # paridad con tipo nominal fijo
    r = i - pi
    q = pi_ext - pi                                           # = −(gap − ss)/η − θ·efp

    out = {
        "mode": "fixed",
        "gap": gap, "pi": pi, "pi_e": pi_ext, "r": r, "i": i,
        **_external_block(p, c, s, gap, r, q, efp, ln_tt, fp),
        "components": comp,
        "coeffs": {"den": den_f, "fp": fp, **c.__dict__},
        "notices": [n.to_dict() for n in fixed_checks(p, c, den_f)],
    }
    return out
