"""Estado estacionario (Parte V del paper): economía cerrada (36–42) y abierta (43–52).

Funciones puras. Unidades: tasas en fracciones decimales; niveles en las unidades de Y^P.
"""
from __future__ import annotations

from dataclasses import dataclass


# --------------------------------------------------------------------------- cerrada

@dataclass(frozen=True)
class ClosedSteadyState:
    K: float
    Y: float
    psi: float       # δ·K/Y (41)
    c_lr: float      # 1 − ψ − τ (42)
    K_Y: float
    mpk: float


def closed_steady_state(A: float, rho_time: float, tau: float, L: float,
                        delta: float, alpha: float) -> ClosedSteadyState:
    """Ec. (39)–(42). Capital total K = L·k*, con k* per cápita de (39)."""
    k_pc = ((rho_time + delta) / ((1 - tau) * alpha * A)) ** (1 / (alpha - 1))
    K = k_pc * L
    Y = A * K ** alpha * L ** (1 - alpha)                 # (36)/(40)
    psi = delta * K / Y                                    # (41)
    mpk = alpha * A * (K / L) ** (alpha - 1)
    return ClosedSteadyState(K=K, Y=Y, psi=psi, c_lr=1 - psi - tau, K_Y=K / Y, mpk=mpk)


# --------------------------------------------------------------------------- abierta

@dataclass(frozen=True)
class OpenSteadyState:
    K: float
    Y: float
    x: float          # P_X·Y_X / Y (49)
    psi: float        # δ·K/Y (51)
    K_Y: float
    L_N: float
    L_X: float
    omega: float      # L_N / L (47c)
    wage_N: float     # producto marginal del trabajo, no transables (47a)
    wage_X: float     # valor del producto marginal del trabajo, exportables (47a)


def _B(A_N: float, A_X: float, P_X: float, L_N: float, L_X: float, alpha: float) -> float:
    return A_N * L_N ** (1 - alpha) + P_X * A_X * L_X ** (1 - alpha)


def wage_equalizing_L_N(A_N: float, A_X: float, P_X: float, L: float, alpha: float) -> float:
    """Ec. (47b)–(47c): L_N/L_X = (P_X·A_X/A_N)^(−1/α)."""
    ratio = (P_X * A_X / A_N) ** (-1 / alpha)
    return L * ratio / (1 + ratio)


def open_steady_state(A_N: float, A_X: float, P_X: float, L: float, alpha: float,
                      tau: float, r_bar: float, delta: float,
                      L_N: float | None = None) -> OpenSteadyState:
    """Ec. (44)–(51). Si L_N es None, se determina por igualación salarial (47) — D-11."""
    if L_N is None:
        L_N = wage_equalizing_L_N(A_N, A_X, P_X, L, alpha)
    L_X = L - L_N
    B = _B(A_N, A_X, P_X, L_N, L_X, alpha)
    K = ((r_bar + delta) / (alpha * (1 - tau) * B)) ** (1 / (alpha - 1))   # (45)
    Y = K ** alpha * B                                                      # (46)
    x = K ** alpha * P_X * A_X * L_X ** (1 - alpha) / Y                     # (48)/(49)
    wage_N = (1 - alpha) * A_N * K ** alpha * L_N ** (-alpha)
    wage_X = (1 - alpha) * P_X * A_X * K ** alpha * L_X ** (-alpha)
    return OpenSteadyState(K=K, Y=Y, x=x, psi=delta * K / Y, K_Y=K / Y, L_N=L_N, L_X=L_X,
                           omega=L_N / L, wage_N=wage_N, wage_X=wage_X)


def coherent_labor_calibration(Y_target: float, x_target: float, P_X: float, L: float,
                               alpha: float, tau: float, r_bar: float,
                               delta: float) -> dict[str, float]:
    """D-17: (A_N, A_X, L_N) que cumplen la igualación salarial (47) y conservan Y^P y x.

    Con salarios iguales y Cobb-Douglas con capital compartido, la participación de un
    sector en el valor del producto es igual a su participación en el empleo: x = L_X/L.
    Entonces L_N = (1−x)·L, P_X·A_X/A_N = (L_N/L_X)^(−α) por (47b), y A_N se escala para
    reproducir Y^P (Y es proporcional a A_N^(1/(1−α)) con el cociente fijo).
    """
    L_N = (1 - x_target) * L
    L_X = L - L_N
    rel = (L_N / L_X) ** (-alpha)                      # P_X·A_X / A_N
    base = open_steady_state(1.0, rel / P_X, P_X, L, alpha, tau, r_bar, delta, L_N=L_N)
    A_N = (Y_target / base.Y) ** (1 - alpha)
    return {"A_N": A_N, "A_X": rel * A_N / P_X, "L_N": L_N}


# --------------------------------------------------------------------------- sección 3

def long_run_open(A_N: float, A_X: float, P_X: float, L: float, alpha: float, tau: float,
                  r_bar: float, delta: float, c_lr: float, L_N: float | None = None,
                  labor_mode: str = "wage_equalization") -> dict:
    """Resultado completo de la sección "Estado estacionario" (abierta), ec. (43)–(52).

    labor_mode: "wage_equalization" (L_N endógeno, ec. 47; D-17) o "exogenous" (L_N dado,
    como en las hojas). c_lr se fija y nx es residual (D-12). Devuelve también "to_params":
    los valores que el botón "Usar este Y^P en los modelos" copia a las secciones 1–4."""
    if labor_mode == "wage_equalization":
        ss = open_steady_state(A_N, A_X, P_X, L, alpha, tau, r_bar, delta)
    elif labor_mode == "exogenous":
        if L_N is None:
            raise ValueError("labor_mode='exogenous' requiere L_N")
        ss = open_steady_state(A_N, A_X, P_X, L, alpha, tau, r_bar, delta, L_N=L_N)
    else:
        raise ValueError(f"labor_mode desconocido: {labor_mode!r}")
    gamma = tau                                   # presupuesto equilibrado (p. 34)
    nx = 1.0 - c_lr - ss.psi - gamma              # D-12
    im = ss.x - nx
    mpk = alpha * ss.Y / ss.K
    notices = []
    if abs(ss.wage_X / ss.wage_N - 1.0) > 1e-9:
        notices.append({"code": "wage_gap", "severity": "warning", "ref": "47, D-17",
                        "value": ss.wage_X / ss.wage_N,
                        "message": "Los salarios difieren entre sectores: la asignación del "
                                   "empleo no cumple la igualación salarial (ec. 47)."})
    if im < 0:
        notices.append({"code": "negative_imports", "severity": "warning", "ref": "50, 52",
                        "value": im, "message": "Las importaciones de largo plazo resultan "
                        "negativas: revisa c, ψ, γ y x."})
    return {
        "Y": ss.Y, "K": ss.K, "K_Y": ss.K_Y, "x": ss.x, "psi": ss.psi, "gamma": gamma,
        "c_lr": c_lr, "nx": nx, "im": im, "z": -nx,
        "L_N": ss.L_N, "L_X": ss.L_X, "omega": ss.omega,
        "wage_N": ss.wage_N, "wage_X": ss.wage_X, "wage_ratio": ss.wage_X / ss.wage_N,
        "mpk": mpk, "mpk_net": (1 - tau) * mpk - delta,   # = r̄ (44)
        "to_params": {"Y_P": ss.Y, "psi": ss.psi, "x": ss.x, "im": im, "gamma": gamma,
                      "c_lr": c_lr, "tau": tau, "r_bar": r_bar},
        "notices": notices,
    }


def long_run_closed(A: float, rho_time: float, tau: float, L: float, delta: float,
                    alpha: float) -> dict:
    """Sección "Estado estacionario" (cerrada), ec. (36)–(42). r̄ = ρ en estado estacionario."""
    ss = closed_steady_state(A, rho_time, tau, L, delta, alpha)
    return {
        "Y": ss.Y, "K": ss.K, "K_Y": ss.K_Y, "psi": ss.psi, "gamma": tau, "c_lr": ss.c_lr,
        "mpk": ss.mpk, "mpk_net": (1 - tau) * ss.mpk - delta,   # = ρ (38)
        "to_params": {"Y_P": ss.Y, "psi": ss.psi, "c_lr": ss.c_lr, "gamma": tau, "tau": tau,
                      "r_bar": rho_time},
        "notices": [],
    }
