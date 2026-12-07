"""Restricciones del modelo: se evalúan y se devuelven como avisos, sin bloquear (D-09)."""
from __future__ import annotations

from .params import Coeffs, Notice, Params


def _common(p: Params) -> list[Notice]:
    out = []
    if not 0.0 < p.sigma_cyc < 1.0:
        out.append(Notice("sigma_cyc_range", "El ahorro cíclico σ_cyc debería estar entre 0 y 1 "
                          "(propensión marginal a consumir entre 0 y 1).", p.sigma_cyc, ref="6b"))
    if p.phi_Ir >= 0:
        out.append(Notice("phi_Ir_sign", "La inversión debería caer cuando sube la tasa real "
                          "(φ_Ir < 0).", p.phi_Ir, ref="2, 7"))
    if p.eta <= 0:
        out.append(Notice("eta_sign", "La elasticidad de la oferta η debe ser positiva.",
                          p.eta, ref="11"))
    lr = p.c_lr + p.psi + p.gamma + p.x - p.im
    if abs(lr - 1.0) > 1e-9:
        out.append(Notice("long_run_identity", "Los ratios de largo plazo no suman 1 "
                          "(c + ψ + γ + x − im): el PIB no coincidirá con la suma de sus "
                          "componentes.", lr, ref="52, D-12"))
    return out


def _coherence(c: Coeffs, p: Params, den: float, ref: str) -> list[Notice]:
    out = []
    real = c.b_RRgap / den + 1.0
    if real <= 0:
        out.append(Notice("coherence_real", "Incoherencia: una relajación discrecional no "
                          "reduciría la tasa real de equilibrio.", real, ref=ref))
    nominal = p.beta_pi / (p.eta * den) + p.beta_gap / den + 1.0
    if nominal <= 0:
        out.append(Notice("coherence_nominal", "Incoherencia: una relajación discrecional no "
                          "reduciría la tasa nominal de equilibrio.", nominal, ref=ref))
    return out


def closed_checks(p: Params, c: Coeffs, den: float) -> list[Notice]:
    out = _common(p)
    if den >= 0:
        out.append(Notice("den_sign", "El denominador del equilibrio debería ser negativo "
                          "(la IS debe tener pendiente menor que la RR).", den, ref="14"))
    out += _coherence(c, p, den, "nota 6")
    return out


def eml_value(c: Coeffs, p: Params, den: float) -> float:
    """D-10: efecto de una relajación unitaria sobre nx = η_nx(b_RRgap/den + 1) + im_cyc/den."""
    return c.eta_nx * (c.b_RRgap / den + 1.0) + p.im_cyc / den


def _external(p: Params, c: Coeffs) -> list[Notice]:
    out = []
    if p.eta_x < 0:
        out.append(Notice("eta_x_sign", "Las exportaciones deberían aumentar con su precio "
                          "relativo (η_x > 0).", p.eta_x, ref="16"))
    if p.eta_im > 0:
        out.append(Notice("eta_im_sign", "Las importaciones deberían caer cuando se encarecen "
                          "(η_im < 0).", p.eta_im, ref="18"))
    if p.im_cyc < 0:
        out.append(Notice("im_cyc_sign", "La propensión marginal a importar debería ser ≥ 0.",
                          p.im_cyc, ref="18"))
    if c.eta_nx <= 0:
        out.append(Notice("marshall_lerner", "No se cumple Marshall-Lerner en sentido estrecho: "
                          "una depreciación no mejora la balanza (η_x − η_im ≤ 0).",
                          c.eta_nx, ref="28"))
    return out


def open_checks(p: Params, c: Coeffs, den: float) -> list[Notice]:
    out = _common(p) + _external(p, c)
    if c.D >= 0:
        out.append(Notice("D_sign", "φ_Ir − η_nx debería ser negativo: una subida de la tasa "
                          "real debe reducir la demanda.", c.D, ref="24"))
    elif abs(c.eta_nx / c.D) >= 1:
        out.append(Notice("efp_net_effect", "|η_nx/(φ_Ir − η_nx)| ≥ 1: el efecto expansivo de la "
                          "depreciación no queda dominado.", c.eta_nx / c.D, ref="p. 22"))
    if den >= 0:
        out.append(Notice("den_sign", "El denominador del equilibrio debería ser negativo.",
                          den, ref="29, 31"))
    out += _coherence(c, p, den, "31")
    eml = eml_value(c, p, den)
    if eml <= 0:
        out.append(Notice("eml", "No se cumple la condición de Marshall-Lerner ampliada: una "
                          "relajación monetaria empeora la balanza comercial.", eml, ref="35, D-10",
                          severity="info"))
    return out


def fixed_checks(p: Params, c: Coeffs, den_f: float) -> list[Notice]:
    out = _common(p) + _external(p, c)
    if den_f <= 0:
        out.append(Notice("den_fixed_sign", "Denominador del equilibrio con tipo fijo no positivo: "
                          "el multiplicador fiscal tendría signo anómalo.", den_f, ref="D-06"))
    return out


def open_checks_expanded(p: Params, c: Coeffs, e, du: float, di: float, eml: float,
                         lam: float = 0.0) -> list[Notice]:
    """Avisos del modelo ampliado (engine.model.expanded). e = ExpandedCoeffs.
    du, di = respuesta de la tasa real y nominal a una unidad de r^DISC; eml = D-10."""
    out = _common(p) + _external(p, c)
    if e.J101 >= 0:
        out.append(Notice("D_sign", "La demanda debería caer cuando sube la tasa de crédito "
                          "(φ_Cr + φ_Ir − η_nx/(1+sp_r) < 0).", e.J101, ref="24, D-13"))
    if e.J95 >= 0:
        out.append(Notice("den_sign", "El denominador del equilibrio debería ser negativo.",
                          e.J95, ref="A6, D-13"))
    if du <= 0:
        out.append(Notice("coherence_real", "Incoherencia: una relajación discrecional no "
                          "reduciría la tasa real de equilibrio.", du, ref="31"))
    if di <= 0:
        out.append(Notice("coherence_nominal", "Incoherencia: una relajación discrecional no "
                          "reduciría la tasa nominal de equilibrio.", di, ref="nota 6, D-18"))
    if eml <= 0:
        out.append(Notice("eml", "No se cumple la condición de Marshall-Lerner ampliada: una "
                          "relajación monetaria empeora la balanza comercial.", eml,
                          ref="35, D-10", severity="info"))
    if not 0.0 <= p.rho_smooth < 1.0:
        out.append(Notice("rho_range", "El suavizado ρ debe estar en [0, 1).", p.rho_smooth,
                          ref="A4"))
    if p.rho_smooth:
        if abs(lam) >= 1.0:
            out.append(Notice("dynamic_unstable", "Dinámica explosiva: con este suavizado la "
                              "tasa de interés amplifica sus propias desviaciones periodo a "
                              "periodo (|λ| ≥ 1).", lam, ref="A4–A6, D-20"))
        elif lam < 0:
            out.append(Notice("dynamic_oscillating", "Dinámica oscilante: tras un shock, las "
                              "variables alternan por encima y por debajo de su valor de "
                              "equilibrio antes de converger (λ < 0).", lam, ref="A4–A6, D-20",
                              severity="info"))
    return out
