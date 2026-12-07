"""Curvas para los gráficos, barridos de estática comparativa, multiplicadores y mapa EML.

Todas las curvas pasan por el equilibrio que devuelve el solucionador (se comprueba en
tests/test_analysis.py). Rejillas y resultados en fracciones decimales (D-08).
"""
from __future__ import annotations

from dataclasses import fields

from .expanded import expanded_coeffs, rr_coeffs, steady_state_nominal_rate
from .open_economy import uses_extensions
from .params import Params, Shocks, coeffs
from .solver import solve


def _as_shocks(s) -> Shocks:
    return s if isinstance(s, Shocks) else Shocks.from_dict(s)


def linspace(a: float, b: float, n: int) -> list[float]:
    return [a + (b - a) * k / (n - 1) for k in range(n)]


# --------------------------------------------------------------------------- IS / RR

def is_rr_curves(p: Params, s, mode: str, gaps: list[float],
                 i_prev: float | None = None) -> dict:
    """Tasa real r en función del gap para la IS y para la RR (o la paridad, en modo fijo).

    closed: IS (12), RR (13). flexible: IS (28), RR (27); con extensiones o ρ, las formas
    del modelo ampliado. fixed: IS con q endógeno y "paridad" r = r̄ + (1−θ)efp − (gap−ss)/η."""
    s = _as_shocks(s)
    c = coeffs(p)
    efp, tt = s.efp_total, s.ln_tt_total
    fp = s.gp - c.mpc * s.tp
    if mode == "closed":
        is_ = [p.r_bar + (g * c.sig_tilde_cyc - fp) / p.phi_Ir for g in gaps]
        rr = [p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * g - c.b_RRss * s.ss + s.r_disc
              for g in gaps]
        return {"gap": gaps, "IS": is_, "RR": rr, "labels": ("IS", "RR")}
    if mode == "fixed":
        def q_of(g):
            return -(g - s.ss) / p.eta - p.theta * efp
        is_ = [p.r_bar + (c.k * g - fp - c.eta_nx * q_of(g) - c.eta_nx_t * tt) / p.phi_Ir
               for g in gaps]
        rr = [p.r_bar + (1 - p.theta) * efp - (g - s.ss) / p.eta for g in gaps]
        return {"gap": gaps, "IS": is_, "RR": rr, "labels": ("IS", "Paridad (tipo fijo)")}
    if mode != "flexible":
        raise ValueError(mode)
    if not uses_extensions(p, s):
        is_ = [p.r_bar + (c.k * g - (fp + c.eta_nx * efp + c.eta_nx_t * tt)) / c.D for g in gaps]
        rr = [p.r_bar + c.b_RRpi * s.pie_gap + c.b_RRgap * g - c.b_RRss * s.ss
              + c.b_RRefp * efp + s.r_disc for g in gaps]
        return {"gap": gaps, "IS": is_, "RR": rr, "labels": ("IS", "RR")}
    rr_c = rr_coeffs(p, c)
    e = expanded_coeffs(p, c, rr_c)
    dd = fp + s.dd_c + s.dd_i
    pi_e = p.pi_star + s.pie_gap
    ip = steady_state_nominal_rate(p) if i_prev is None else i_prev
    smooth = p.rho_smooth * (ip - pi_e - p.r_bar)
    is_ = [p.r_bar + ((e.J98 * g - e.J106 * efp - c.eta_nx_t * tt - dd) / e.J101
                      - p.spread_gap * g - p.spread_efp * efp) / e.one_sp for g in gaps]
    rr = [p.r_bar + rr_c.b_pi * s.pie_gap + rr_c.b_gap * g - rr_c.b_ss * s.ss
          + rr_c.b_efp * efp + s.r_disc + smooth for g in gaps]
    return {"gap": gaps, "IS": is_, "RR": rr, "labels": ("IS", "RR")}


# --------------------------------------------------------------------------- Phillips, Taylor, NX

def phillips_curve(p: Params, s, mode: str, gaps: list[float]) -> dict:
    """Inflación en función del gap: (11) cerrada, (26) abierta; anclada en π^EXT si es fijo."""
    s = _as_shocks(s)
    if mode == "fixed":
        anchor = p.pi_ext + s.pi_ext_gap
    else:
        anchor = p.pi_star + s.pie_gap
    shift = 0.0 if mode == "closed" else p.theta * s.efp_total
    return {"gap": gaps, "pi": [anchor + (g - s.ss) / p.eta + shift for g in gaps]}


def taylor_curve(p: Params, s, gap: float, pis: list[float]) -> dict:
    """Regla de Taylor (25): tasa nominal en función de la inflación, dado el gap."""
    s = _as_shocks(s)
    pi_e = p.pi_star + s.pie_gap
    i = [p.r_bar + pi_e + p.beta_pi * (x - p.pi_star) + p.beta_gap * gap
         + p.beta_efp * s.efp_total + s.r_disc for x in pis]
    return {"pi": pis, "i": i}


def nx_q_line(p: Params, s, gap: float, qs: list[float]) -> dict:
    """Ec. (30): exportaciones netas/Y^P frente al tipo de cambio real (índice base 100),
    dados el gap y los términos de intercambio (Fig. 5, panel inferior)."""
    s = _as_shocks(s)
    c = coeffs(p)
    tt = s.ln_tt_total
    nx = [p.x - p.im + c.eta_nx * q + c.eta_nx_t * tt - p.im_cyc * gap for q in qs]
    return {"q": qs, "q_index": [100 * (1 + q) for q in qs], "nx_ratio": nx}


# --------------------------------------------------------------------------- barridos

PARAM_FIELDS = {f.name for f in fields(Params)}
SHOCK_FIELDS = {f.name for f in fields(Shocks)}


def sweep(p: Params, s, mode: str, name: str, values: list[float],
          outputs: tuple[str, ...] = ("gap", "pi", "r", "i")) -> dict:
    """Estática comparativa: resuelve para cada valor de un parámetro o de un shock."""
    s = _as_shocks(s)
    res = {k: [] for k in outputs}
    for v in values:
        if name in PARAM_FIELDS:
            r = solve(p.with_(**{name: v}), s, mode)
        elif name in SHOCK_FIELDS:
            r = solve(p, Shocks(**{**s.__dict__, name: v}), mode)
        else:
            raise KeyError(f"{name!r} no es un parámetro ni un shock")
        for k in outputs:
            res[k].append(r.get(k, float("nan")))
    return {"name": name, "values": values, **res}


MULTIPLIER_SHOCKS = {
    "closed": ("gp", "tp", "ss", "pie_gap", "r_disc"),
    "flexible": ("gp", "tp", "ss", "pie_gap", "r_disc", "efp", "ln_tt", "dd_c", "dd_i"),
    "fixed": ("gp", "tp", "ss", "efp", "ln_tt", "pi_ext_gap"),
}


def multipliers(p: Params, mode: str,
                outputs: tuple[str, ...] = ("gap", "pi", "r", "i", "q", "nx_ratio")) -> dict:
    """Efecto de una unidad de cada shock sobre cada variable (el modelo es lineal)."""
    base = solve(p, Shocks(), mode)
    out = {}
    for sh in MULTIPLIER_SHOCKS[mode]:
        # dd_c y dd_i en modo flexible delegan en el modelo ampliado (siguen siendo válidos)
        r = solve(p, Shocks(**{sh: 1.0}), mode)
        out[sh] = {k: r[k] - base[k] for k in outputs if k in r}
    return out


def eml_map(p: Params, eta_nx_values: list[float], im_cyc_values: list[float]) -> dict:
    """Condición EML (D-10) sobre una rejilla (η_nx, im_cyc). η_im se mantiene y se ajusta
    η_x = η_im + η_nx. Valor > 0: una relajación monetaria mejora la balanza comercial."""
    z = []
    for imc in im_cyc_values:
        row = []
        for enx in eta_nx_values:
            r = solve(p.with_(eta_x=p.eta_im + enx, im_cyc=imc), Shocks(), "flexible")
            row.append(r["coeffs"]["eml"])
        z.append(row)
    return {"eta_nx": eta_nx_values, "im_cyc": im_cyc_values, "eml": z}
