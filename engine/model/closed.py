"""Economía cerrada (Partes II–III, ec. 6b–14). Ver docs/model_spec.md §1."""
from __future__ import annotations

from .checks import closed_checks
from .params import Params, Shocks, coeffs, require_no_extensions


def solve_closed(p: Params, s: Shocks) -> dict:
    require_no_extensions(p, s)
    c = coeffs(p)
    fp = s.gp - c.mpc * s.tp                                  # impulso fiscal
    den = c.sig_tilde_cyc / p.phi_Ir - c.b_RRgap              # denominador de (14)

    comp = {                                                  # Fig. 1, componentes (a)–(d)
        "expectations": c.b_RRpi * s.pie_gap / den,
        "supply": -c.b_RRss * s.ss / den,                     # (b) se resta
        "fiscal": (fp / p.phi_Ir) / den,
        "monetary": s.r_disc / den,
    }
    gap = sum(comp.values())                                  # (14)

    pi_e = p.pi_star + s.pie_gap
    pi = pi_e + (gap - s.ss) / p.eta                          # (11)
    r = p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * gap - c.b_RRss * s.ss + s.r_disc   # (13)
    i = r + pi

    demand = {                                                # Fig. 2, % de Y^P
        "C": c.mpc * ((1 - p.tau_c) * gap - s.tp),
        "I": p.phi_Ir * (r - p.r_bar),
        "G": s.gp,
    }
    Y = p.Y_P * (1 + gap)
    levels = {
        "Y": Y,
        "C": p.Y_P * (p.c_lr + demand["C"]),                  # (6b)
        "I": p.Y_P * (p.psi + demand["I"]),                   # (7)
        "G": p.Y_P * (p.gamma + demand["G"]),                 # (3)
    }
    return {
        "mode": "closed",
        "gap": gap, "pi": pi, "pi_e": pi_e, "r": r, "i": i,
        **levels,
        "components": comp,
        "demand": demand,
        "coeffs": {"den": den, "fp": fp, **c.__dict__},
        "notices": [n.to_dict() for n in closed_checks(p, c, den)],
    }
