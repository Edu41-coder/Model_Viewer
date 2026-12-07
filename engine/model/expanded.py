"""Economía abierta ampliada, tipo de cambio flexible: hoja "Macronia" (D-13, D-19) y
suavizado de tasas del apéndice (A4–A6, D-16). Ver docs/model_spec.md §5.

Contiene al modelo del paper (§2) como caso particular cuando las extensiones valen 0.

Notación (celdas de la hoja ampliada entre corchetes):
  u   = r − r̄                       desviación de la tasa real de política
  sp  = sp_0 + sp_gap·gap + sp_r·u + sp_efp·efp      spread de crédito     [W84]
  v   = r_cm − r̄ − sp_0 = (1+sp_r)u + sp_gap·gap + sp_efp·efp             [W89−(C34+F71)]
  dd  = fp + d_C + d_I              shocks de demanda interna             [W4]
  IS:  J98·gap = J101·v + J106·efp + η̃_nx·lnTT + dd
  RR:  u = b̃_π(π^e−π*) + b̃_gap·gap − b̃_ss·ss + b̃_efp·efp + r^DISC + ρ(i_{t−1} − π^e − r̄)
  con  J98  = 1 − mpc(1−τ_cyc) − φ_Icyc − g_cyc + im_cyc − η_nx·sp_gap/(1+sp_r)
       J101 = φ_Cr + φ_Ir − η_nx/(1+sp_r)
       J106 = η_nx·(1 + sp_efp/(1+sp_r))
       J103 = (1+sp_r)·b̃_gap + sp_gap
       J95  = J98/J101 − J103   (denominador; debe ser < 0)
"""
from __future__ import annotations

from dataclasses import dataclass

from .checks import open_checks_expanded
from .params import Coeffs, Params, Shocks, coeffs


@dataclass(frozen=True)
class RRCoeffs:
    """Coeficientes de la curva RR, con suavizado ρ (A5b, corregido por D-16)."""
    b_pi: float
    b_gap: float
    b_ss: float
    b_efp: float


def rr_coeffs(p: Params, c: Coeffs) -> RRCoeffs:
    rho = p.rho_smooth
    return RRCoeffs(
        b_pi=(1 - rho) * c.b_RRpi,
        b_gap=(1 - rho) * c.b_RRgap - rho / p.eta,
        b_ss=(1 - rho) * c.b_RRss - rho / p.eta,
        b_efp=(1 - rho) * c.b_RRefp - rho * p.theta,          # D-16: −ρθ (el paper imprime ρ/θ)
    )


@dataclass(frozen=True)
class ExpandedCoeffs:
    J98: float
    J101: float
    J103: float
    J106: float
    J95: float
    one_sp: float      # 1 + sp_r


def expanded_coeffs(p: Params, c: Coeffs, rr: RRCoeffs) -> ExpandedCoeffs:
    one_sp = 1.0 + p.spread_policy
    J98 = (1.0 - c.mpc * (1.0 - p.tau_c) - p.phi_Icyc - p.g_cyc + p.im_cyc
           - c.eta_nx * p.spread_gap / one_sp)
    J101 = p.phi_Cr + p.phi_Ir - c.eta_nx / one_sp
    J106 = c.eta_nx * (1.0 + p.spread_efp / one_sp)
    J103 = one_sp * rr.b_gap + p.spread_gap
    return ExpandedCoeffs(J98=J98, J101=J101, J103=J103, J106=J106,
                          J95=J98 / J101 - J103, one_sp=one_sp)


def steady_state_nominal_rate(p: Params) -> float:
    return p.r_bar + p.pi_star


def solve_open_expanded(p: Params, s: Shocks, i_prev: float | None = None) -> dict:
    """Equilibrio de un periodo. i_prev = tasa nominal del periodo anterior (por defecto,
    la de estado estacionario r̄ + π*). Con ρ = 0, i_prev no influye."""
    c = coeffs(p)
    rr = rr_coeffs(p, c)
    e = expanded_coeffs(p, c, rr)
    if i_prev is None:
        i_prev = steady_state_nominal_rate(p)
    if s.ka:                                                  # cuenta de capital (D-30)
        from .open_economy import with_capital_account
        return with_capital_account(p, s, lambda p_, s_: solve_open_expanded(p_, s_, i_prev))
    efp, ln_tt = s.efp_total, s.ln_tt_total
    fp = s.gp - c.mpc * s.tp
    pi_e = p.pi_star + s.pie_gap
    smooth = p.rho_smooth * (i_prev - pi_e - p.r_bar)         # parte de r̃^DISC (A5b)

    comp = {
        "expectations": e.one_sp * rr.b_pi * s.pie_gap / e.J95,
        "supply": -e.one_sp * rr.b_ss * s.ss / e.J95,          # D-19: la hoja omite /J95
        "fiscal": (fp / e.J101) / e.J95,
        "private_demand": ((s.dd_c + s.dd_i) / e.J101) / e.J95,
        "monetary": e.one_sp * s.r_disc / e.J95,
        "smoothing": e.one_sp * smooth / e.J95,
        "efp_domestic": (e.one_sp * rr.b_efp + p.spread_efp) * efp / e.J95,
        "efp_exchange": (e.J106 / e.J101) * efp / e.J95,
        "terms_of_trade": (c.eta_nx_t * ln_tt / e.J101) / e.J95,
    }
    gap = sum(comp.values())

    pi = pi_e + (gap - s.ss) / p.eta + p.theta * efp           # (26)
    u = (rr.b_pi * s.pie_gap + rr.b_gap * gap - rr.b_ss * s.ss + rr.b_efp * efp
         + s.r_disc + smooth)                                  # (A5b)
    r = p.r_bar + u
    i = r + pi
    spread = p.spread_0 + p.spread_gap * gap + p.spread_policy * u + p.spread_efp * efp
    v = e.one_sp * u + p.spread_gap * gap + p.spread_efp * efp  # r_cm − r̄ − sp_0
    q = efp - u
    rpx = q + (1 - p.nu) * ln_tt
    rpim = q - p.nu * ln_tt

    demand = {
        "C": c.mpc * ((1 - p.tau_c) * gap - s.tp) + p.phi_Cr * v + s.dd_c,
        "I": p.phi_Icyc * gap + p.phi_Ir * v + s.dd_i,          # D-13: d_I en % de Y^P
        "G": p.g_cyc * gap + s.gp,
        "X": p.eta_x * rpx,
        "IM": p.im_cyc * gap + p.eta_im * rpim,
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
    nx_ratio = p.x - p.im + demand["NX"]

    # respuestas a una unidad de r^DISC (coherencia y EML; D-09, D-10)
    dgap = e.one_sp / e.J95
    du = rr.b_gap * dgap + 1.0
    di = du + dgap / p.eta
    eml = c.eta_nx * du + p.im_cyc * dgap
    # raíz de la dinámica con suavizado: i_t − i* = λ·(i_{t−1} − i*) sin shocks (D-20)
    lam = p.rho_smooth * di

    return {
        "mode": "flexible", "model": "expanded",
        "gap": gap, "pi": pi, "pi_e": pi_e, "r": r, "i": i,
        "spread": spread, "r_credit": r + spread,
        "q": q, "q_index": 100.0 * (1.0 + q), "rpx": rpx, "rpim": rpim,
        "nx_ratio": nx_ratio, "nx_baseline": p.x - p.im, "nx_gap": nx_ratio - (p.x - p.im),
        "efp": efp, "ln_tt": ln_tt, "i_prev": i_prev,
        "rel_prices": {
            "rpx": {"domestic": -u, "efp": efp, "tt": (1 - p.nu) * ln_tt},
            "rpim": {"domestic": -u, "efp": efp, "tt": -p.nu * ln_tt},
        },
        **levels,
        "components": comp,
        "demand": demand,
        "coeffs": {"den": e.J95, "fp": fp, "eml": eml, "d_r_d_disc": du, "d_i_d_disc": di,
                   "lambda": lam,
                   **e.__dict__, **{f"rr_{k}": v for k, v in rr.__dict__.items()},
                   **c.__dict__},
        "notices": [n.to_dict() for n in open_checks_expanded(p, c, e, du, di, eml, lam)],
    }
