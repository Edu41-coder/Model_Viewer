// Restricciones del modelo: se devuelven como avisos, sin bloquear (D-09).
// Réplica de engine/model/checks.py (mismos códigos y mensajes).
import { notice } from "./params.js";

function common(p) {
  const out = [];
  if (!(0.0 < p.sigma_cyc && p.sigma_cyc < 1.0)) {
    out.push(notice("sigma_cyc_range", "El ahorro cíclico σ_cyc debería estar entre 0 y 1 " +
      "(propensión marginal a consumir entre 0 y 1).", p.sigma_cyc, "6b"));
  }
  if (p.phi_Ir >= 0) {
    out.push(notice("phi_Ir_sign", "La inversión debería caer cuando sube la tasa real " +
      "(φ_Ir < 0).", p.phi_Ir, "2, 7"));
  }
  if (p.eta <= 0) {
    out.push(notice("eta_sign", "La elasticidad de la oferta η debe ser positiva.", p.eta, "11"));
  }
  const lr = p.c_lr + p.psi + p.gamma + p.x - p.im;
  if (Math.abs(lr - 1.0) > 1e-9) {
    out.push(notice("long_run_identity", "Los ratios de largo plazo no suman 1 " +
      "(c + ψ + γ + x − im): el PIB no coincidirá con la suma de sus componentes.", lr, "52, D-12"));
  }
  return out;
}

function coherence(c, p, den, ref) {
  const out = [];
  const real = c.b_RRgap / den + 1.0;
  if (real <= 0) {
    out.push(notice("coherence_real", "Incoherencia: una relajación discrecional no " +
      "reduciría la tasa real de equilibrio.", real, ref));
  }
  const nominal = p.beta_pi / (p.eta * den) + p.beta_gap / den + 1.0;
  if (nominal <= 0) {
    out.push(notice("coherence_nominal", "Incoherencia: una relajación discrecional no " +
      "reduciría la tasa nominal de equilibrio.", nominal, ref));
  }
  return out;
}

export function closedChecks(p, c, den) {
  const out = common(p);
  if (den >= 0) {
    out.push(notice("den_sign", "El denominador del equilibrio debería ser negativo " +
      "(la IS debe tener pendiente menor que la RR).", den, "14"));
  }
  return out.concat(coherence(c, p, den, "nota 6"));
}

/** D-10: efecto de una relajación unitaria sobre nx = η_nx(b_RRgap/den + 1) + im_cyc/den. */
export function emlValue(c, p, den) {
  return c.eta_nx * (c.b_RRgap / den + 1.0) + p.im_cyc / den;
}

function external(p, c) {
  const out = [];
  if (p.eta_x < 0) {
    out.push(notice("eta_x_sign", "Las exportaciones deberían aumentar con su precio " +
      "relativo (η_x > 0).", p.eta_x, "16"));
  }
  if (p.eta_im > 0) {
    out.push(notice("eta_im_sign", "Las importaciones deberían caer cuando se encarecen " +
      "(η_im < 0).", p.eta_im, "18"));
  }
  if (p.im_cyc < 0) {
    out.push(notice("im_cyc_sign", "La propensión marginal a importar debería ser ≥ 0.",
      p.im_cyc, "18"));
  }
  if (c.eta_nx <= 0) {
    out.push(notice("marshall_lerner", "No se cumple Marshall-Lerner en sentido estrecho: " +
      "una depreciación no mejora la balanza (η_x − η_im ≤ 0).", c.eta_nx, "28"));
  }
  return out;
}

export function openChecks(p, c, den) {
  let out = common(p).concat(external(p, c));
  if (c.D >= 0) {
    out.push(notice("D_sign", "φ_Ir − η_nx debería ser negativo: una subida de la tasa " +
      "real debe reducir la demanda.", c.D, "24"));
  } else if (Math.abs(c.eta_nx / c.D) >= 1) {
    out.push(notice("efp_net_effect", "|η_nx/(φ_Ir − η_nx)| ≥ 1: el efecto expansivo de la " +
      "depreciación no queda dominado.", c.eta_nx / c.D, "p. 22"));
  }
  if (den >= 0) {
    out.push(notice("den_sign", "El denominador del equilibrio debería ser negativo.", den, "29, 31"));
  }
  out = out.concat(coherence(c, p, den, "31"));
  const eml = emlValue(c, p, den);
  if (eml <= 0) {
    out.push(notice("eml", "No se cumple la condición de Marshall-Lerner ampliada: una " +
      "relajación monetaria empeora la balanza comercial.", eml, "35, D-10", "info"));
  }
  return out;
}

export function fixedChecks(p, c, denF) {
  const out = common(p).concat(external(p, c));
  if (denF <= 0) {
    out.push(notice("den_fixed_sign", "Denominador del equilibrio con tipo fijo no positivo: " +
      "el multiplicador fiscal tendría signo anómalo.", denF, "D-06"));
  }
  return out;
}

/** Avisos del modelo ampliado. e = coeficientes ampliados; du, di = respuesta de la tasa
 *  real y nominal a una unidad de r^DISC; eml = D-10; lam = raíz dinámica (D-20). */
export function openChecksExpanded(p, c, e, du, di, eml, lam = 0.0) {
  const out = common(p).concat(external(p, c));
  if (e.J101 >= 0) {
    out.push(notice("D_sign", "La demanda debería caer cuando sube la tasa de crédito " +
      "(φ_Cr + φ_Ir − η_nx/(1+sp_r) < 0).", e.J101, "24, D-13"));
  }
  if (e.J95 >= 0) {
    out.push(notice("den_sign", "El denominador del equilibrio debería ser negativo.", e.J95, "A6, D-13"));
  }
  if (du <= 0) {
    out.push(notice("coherence_real", "Incoherencia: una relajación discrecional no " +
      "reduciría la tasa real de equilibrio.", du, "31"));
  }
  if (di <= 0) {
    out.push(notice("coherence_nominal", "Incoherencia: una relajación discrecional no " +
      "reduciría la tasa nominal de equilibrio.", di, "nota 6, D-18"));
  }
  if (eml <= 0) {
    out.push(notice("eml", "No se cumple la condición de Marshall-Lerner ampliada: una " +
      "relajación monetaria empeora la balanza comercial.", eml, "35, D-10", "info"));
  }
  if (!(0.0 <= p.rho_smooth && p.rho_smooth < 1.0)) {
    out.push(notice("rho_range", "El suavizado ρ debe estar en [0, 1).", p.rho_smooth, "A4"));
  }
  if (p.rho_smooth) {
    if (Math.abs(lam) >= 1.0) {
      out.push(notice("dynamic_unstable", "Dinámica explosiva: con este suavizado la " +
        "tasa de interés amplifica sus propias desviaciones periodo a periodo (|λ| ≥ 1).",
        lam, "A4–A6, D-20"));
    } else if (lam < 0) {
      out.push(notice("dynamic_oscillating", "Dinámica oscilante: tras un shock, las " +
        "variables alternan por encima y por debajo de su valor de equilibrio antes de " +
        "converger (λ < 0).", lam, "A4–A6, D-20", "info"));
    }
  }
  return out;
}
