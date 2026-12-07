// Estado estacionario (Parte V): cerrada (36–42) y abierta (43–52).
// Réplica de engine/model/steady_state.py (D-11, D-12, D-17).

export function closedSteadyState(A, rhoTime, tau, L, delta, alpha) {
  const kpc = ((rhoTime + delta) / ((1 - tau) * alpha * A)) ** (1 / (alpha - 1));   // (39)
  const K = kpc * L;
  const Y = A * K ** alpha * L ** (1 - alpha);                 // (36)/(40)
  const psi = delta * K / Y;                                   // (41)
  const mpk = alpha * A * (K / L) ** (alpha - 1);
  return { K, Y, psi, c_lr: 1 - psi - tau, K_Y: K / Y, mpk };
}

const bTerm = (A_N, A_X, P_X, L_N, L_X, alpha) =>
  A_N * L_N ** (1 - alpha) + P_X * A_X * L_X ** (1 - alpha);

/** Ec. (47b)–(47c): L_N/L_X = (P_X·A_X/A_N)^(−1/α). */
export function wageEqualizingLN(A_N, A_X, P_X, L, alpha) {
  const ratio = (P_X * A_X / A_N) ** (-1 / alpha);
  return L * ratio / (1 + ratio);
}

/** Ec. (44)–(51). Si L_N es null, se determina por igualación salarial (47) — D-11. */
export function openSteadyState(A_N, A_X, P_X, L, alpha, tau, r_bar, delta, L_N = null) {
  if (L_N === null || L_N === undefined) L_N = wageEqualizingLN(A_N, A_X, P_X, L, alpha);
  const L_X = L - L_N;
  const B = bTerm(A_N, A_X, P_X, L_N, L_X, alpha);
  const K = ((r_bar + delta) / (alpha * (1 - tau) * B)) ** (1 / (alpha - 1));   // (45)
  const Y = K ** alpha * B;                                                     // (46)
  const x = K ** alpha * P_X * A_X * L_X ** (1 - alpha) / Y;                    // (48)/(49)
  const wage_N = (1 - alpha) * A_N * K ** alpha * L_N ** (-alpha);
  const wage_X = (1 - alpha) * P_X * A_X * K ** alpha * L_X ** (-alpha);
  return { K, Y, x, psi: delta * K / Y, K_Y: K / Y, L_N, L_X, omega: L_N / L, wage_N, wage_X };
}

/** D-17: (A_N, A_X, L_N) con igualación salarial que conservan Y^P y x. */
export function coherentLaborCalibration(Y_target, x_target, P_X, L, alpha, tau, r_bar, delta) {
  const L_N = (1 - x_target) * L;
  const L_X = L - L_N;
  const rel = (L_N / L_X) ** (-alpha);
  const base = openSteadyState(1.0, rel / P_X, P_X, L, alpha, tau, r_bar, delta, L_N);
  const A_N = (Y_target / base.Y) ** (1 - alpha);
  return { A_N, A_X: rel * A_N / P_X, L_N };
}

/** Sección "Estado estacionario" (abierta), ec. (43)–(52). c_lr dado, nx residual (D-12). */
export function longRunOpen({ A_N, A_X, P_X, L, alpha, tau, r_bar, delta, c_lr,
  L_N = null, labor_mode = "wage_equalization" }) {
  let ss;
  if (labor_mode === "wage_equalization") {
    ss = openSteadyState(A_N, A_X, P_X, L, alpha, tau, r_bar, delta);
  } else if (labor_mode === "exogenous") {
    if (L_N === null || L_N === undefined) throw new Error("labor_mode='exogenous' requiere L_N");
    ss = openSteadyState(A_N, A_X, P_X, L, alpha, tau, r_bar, delta, L_N);
  } else {
    throw new Error(`labor_mode desconocido: '${labor_mode}'`);
  }
  const gamma = tau;                                           // presupuesto equilibrado (p. 34)
  const nx = 1.0 - c_lr - ss.psi - gamma;                      // D-12
  const im = ss.x - nx;
  const mpk = alpha * ss.Y / ss.K;
  const notices = [];
  if (Math.abs(ss.wage_X / ss.wage_N - 1.0) > 1e-9) {
    notices.push({ code: "wage_gap", severity: "warning", ref: "47, D-17",
      value: ss.wage_X / ss.wage_N,
      message: "Los salarios difieren entre sectores: la asignación del empleo no cumple " +
        "la igualación salarial (ec. 47)." });
  }
  if (im < 0) {
    notices.push({ code: "negative_imports", severity: "warning", ref: "50, 52", value: im,
      message: "Las importaciones de largo plazo resultan negativas: revisa c, ψ, γ y x." });
  }
  return {
    Y: ss.Y, K: ss.K, K_Y: ss.K_Y, x: ss.x, psi: ss.psi, gamma,
    c_lr, nx, im, z: -nx,
    L_N: ss.L_N, L_X: ss.L_X, omega: ss.omega,
    wage_N: ss.wage_N, wage_X: ss.wage_X, wage_ratio: ss.wage_X / ss.wage_N,
    mpk, mpk_net: (1 - tau) * mpk - delta,                     // = r̄ (44)
    to_params: { Y_P: ss.Y, psi: ss.psi, x: ss.x, im, gamma, c_lr, tau, r_bar },
    notices,
  };
}

/** Sección "Estado estacionario" (cerrada), ec. (36)–(42). r̄ = ρ. */
export function longRunClosed({ A, rho_time, tau, L, delta, alpha }) {
  const ss = closedSteadyState(A, rho_time, tau, L, delta, alpha);
  return {
    Y: ss.Y, K: ss.K, K_Y: ss.K_Y, psi: ss.psi, gamma: tau, c_lr: ss.c_lr,
    mpk: ss.mpk, mpk_net: (1 - tau) * ss.mpk - delta,          // = ρ (38)
    to_params: { Y_P: ss.Y, psi: ss.psi, c_lr: ss.c_lr, gamma: tau, tau, r_bar: rho_time },
    notices: [],
  };
}
