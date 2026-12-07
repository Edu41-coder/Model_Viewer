"""Vía C — filtro de Kalman: modelo de componentes no observados con curva de Phillips.

Modelo (y = 100·ln Y; brecha c en % del potencial; inflación en puntos porcentuales):

    y_t        = y*_t + c_t                                   (medida, sin error)
    π_t − π^e_t = κ·c_t + ε^π_t                                (Phillips, como la ec. 11/26)
    y*_t       = y*_{t−1} + g_{t−1} + ε^*_t                     (potencial)
    g_t        = g_{t−1} + ε^g_t                                (crecimiento potencial)
    c_t        = φ1 c_{t−1} + φ2 c_{t−2} + ε^c_t                (ciclo AR(2) estacionario)

Se estiman por máxima verosimilitud φ1, φ2, κ, σ*, σ_c y σ_π. La suavidad del crecimiento
potencial se fija con σ_g = σ_c/√λ (λ como en el HP), porque σ_g suele no estar identificada
("pile-up" en cero). Sin serie de inflación, el modelo se reduce a componentes no observados.
Se informa tanto del potencial suavizado (dos colas) como del filtrado (en tiempo real).
"""
from __future__ import annotations

import warnings

import numpy as np
from statsmodels.tsa.statespace.initialization import Initialization
from statsmodels.tsa.statespace.mlemodel import MLEModel

from .filters import hp_trend

# Cota de la persistencia del ciclo φ1+φ2 (D-26): sin ella, con datos anuales de Bolivia el
# AR(2) llega a la raíz unitaria y el potencial deja de estar identificado (bandas infinitas).
MAX_PERSISTENCE = 0.95


class UCPhillips(MLEModel):
    def __init__(self, endog: np.ndarray, lam: float, phillips: bool,
                 max_persistence: float = MAX_PERSISTENCE):
        super().__init__(endog, k_states=4, k_posdef=3)
        self.lam = lam
        self.max_persistence = max_persistence
        self.phillips = phillips
        self["transition"] = np.array([[1.0, 1.0, 0, 0], [0, 1.0, 0, 0],
                                       [0, 0, 0, 0], [0, 0, 1.0, 0]])
        self["selection"] = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0], [0, 0, 0]])
        design = np.zeros((self.k_endog, 4))
        design[0, 0] = design[0, 2] = 1.0
        self["design"] = design
        init = Initialization(4)
        init.set((0, 2), "diffuse")
        init.set((2, 4), "stationary")
        self.ssm.initialization = init

    @property
    def param_names(self):
        names = ["u_sum", "u_phi2", "sigma_star", "sigma_c"]
        return names + (["kappa", "sigma_pi"] if self.phillips else [])

    @property
    def start_params(self):
        return self._start

    def set_start(self, start: np.ndarray):
        self._start = np.asarray(start, dtype=float)

    # Parámetros 0–1 sin restringir (u_sum, u_phi2); se transforman en ar_coeffs (D-26).
    def transform_params(self, u):
        p = np.array(u, dtype=float)
        p[2:4] = np.exp(u[2:4])
        if self.phillips:
            p[5] = np.exp(u[5])
        return p

    def untransform_params(self, p):
        u = np.array(p, dtype=float)
        u[2:4] = np.log(p[2:4])
        if self.phillips:
            u[5] = np.log(p[5])
        return u

    def ar_coeffs(self, u_sum, u_phi2):
        """(u_sum, u_phi2) → AR(2) estacionario con persistencia φ1+φ2 acotada (D-26).

        s = φ1+φ2 = m·tanh(u_sum), |s| < m;  φ2 ∈ (−m, (1+s)/2) por una logística.
        Así se cumplen φ2 > −1, φ1+φ2 < 1 y φ2−φ1 < 1 (triángulo de estacionariedad).
        """
        m = self.max_persistence
        s = m * np.tanh(u_sum)
        lo, hi = -m, (1.0 + s) / 2.0 - 1e-6
        phi2 = lo + (hi - lo) / (1.0 + np.exp(-u_phi2))
        return s - phi2, phi2

    def ar_uncoeffs(self, phi1, phi2):
        """Inversa aproximada (valores iniciales): recorta a la región admisible."""
        m = self.max_persistence
        s = float(np.clip(phi1 + phi2, -0.98 * m, 0.98 * m))
        lo, hi = -m, (1.0 + s) / 2.0 - 1e-6
        f = float(np.clip((phi2 - lo) / (hi - lo), 0.02, 0.98))
        return float(np.arctanh(s / m)), float(np.log(f / (1.0 - f)))

    def update(self, params, **kwargs):
        params = super().update(params, **kwargs)
        phi1, phi2 = self.ar_coeffs(params[0], params[1])
        self["transition", 2, 2] = phi1
        self["transition", 2, 3] = phi2
        s_star, s_c = params[2], params[3]
        s_g = s_c / np.sqrt(self.lam)
        self["state_cov"] = np.diag([s_star ** 2, s_g ** 2, s_c ** 2])
        if self.phillips:
            self["design", 1, 2] = params[4]
            self["obs_cov"] = np.diag([0.0, params[5] ** 2])
        else:
            self["obs_cov"] = np.zeros((1, 1))


def _ar2_ols(c: np.ndarray) -> tuple[float, float, float]:
    X = np.column_stack([c[1:-1], c[:-2]])
    b, *_ = np.linalg.lstsq(X, c[2:], rcond=None)
    resid = c[2:] - X @ b
    return float(b[0]), float(b[1]), float(resid.std())


def kalman_potential(Y: np.ndarray, lam: float, infl_gap: np.ndarray | None = None,
                     maxiter: int = 500, max_persistence: float = MAX_PERSISTENCE) -> dict:
    """infl_gap = π − π^e en fracción decimal (NaN permitidos), o None para no usar Phillips."""
    y = 100.0 * np.log(Y)
    phillips = infl_gap is not None and np.isfinite(infl_gap).sum() >= 8
    if phillips:
        endog = np.column_stack([y, 100.0 * infl_gap])
    else:
        endog = y[:, None]
    # valores iniciales a partir del HP
    tr = hp_trend(y, lam)
    c0 = y - tr
    phi1, phi2, s_c = _ar2_ols(c0)
    mod = UCPhillips(endog, lam, phillips, max_persistence)
    u1, u2 = mod.ar_uncoeffs(phi1, phi2)
    start = [u1, u2, max(0.1 * s_c, 1e-3), max(s_c, 1e-3)]
    if phillips:
        ok = np.isfinite(endog[:, 1])
        xk, yk = c0[ok], endog[ok, 1]
        kappa = float(np.dot(xk, yk) / max(np.dot(xk, xk), 1e-12))
        start += [kappa, max(float(np.std(yk - kappa * xk)), 1e-3)]
    mod.set_start(np.array(start))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = mod.fit(disp=False, maxiter=maxiter, method="lbfgs")
    converged = bool(res.mle_retvals.get("converged", False)) if res.mle_retvals else False
    p = res.params
    phi1, phi2 = mod.ar_coeffs(p[0], p[1])
    sm = res.smoothed_state
    ystar_s, ystar_f = sm[0], res.filtered_state[0]
    sd_c = np.sqrt(np.maximum(res.smoothed_state_cov[2, 2, :], 0.0))
    Yp = np.exp(ystar_s / 100.0)
    Yp_f = np.exp(ystar_f / 100.0)
    out = {
        "Y_P": Yp, "gap": Y / Yp - 1.0,
        "Y_P_filtered": Yp_f, "gap_filtered": Y / Yp_f - 1.0,
        "gap_lo": np.exp((sm[2] - 1.96 * sd_c) / 100.0) - 1.0,
        "gap_hi": np.exp((sm[2] + 1.96 * sd_c) / 100.0) - 1.0,
        "growth_potential": sm[1] / 100.0,        # por periodo, en log
        "estimates": {"phi1": float(phi1), "phi2": float(phi2),
                      "sigma_star": float(p[2]) / 100.0, "sigma_c": float(p[3]) / 100.0,
                      "sigma_g": float(p[3]) / np.sqrt(lam) / 100.0, "lambda": lam,
                      "max_persistence": max_persistence},
        "loglike": float(res.llf), "converged": converged, "phillips": phillips,
        "notices": [],
    }
    if phillips:
        out["estimates"]["kappa"] = float(p[4])                  # p.p. de inflación por 1 % de gap
        out["estimates"]["sigma_pi"] = float(p[5]) / 100.0
        if p[4] <= 0:
            out["notices"].append({"code": "kappa_sign", "severity": "warning", "ref": "11, 26",
                                   "value": float(p[4]),
                                   "message": "La pendiente estimada de la curva de Phillips no es "
                                              "positiva: la inflación no informa sobre el gap."})
    else:
        why = ("por elección o por defecto del conjunto de datos" if infl_gap is None
               else "no hay serie de inflación suficiente")
        out["notices"].append({"code": "kalman_no_phillips", "severity": "info", "ref": "",
                               "value": None,
                               "message": "Modelo de componentes no observados sin curva de "
                                          f"Phillips ({why})."})
    if not converged:
        out["notices"].append({"code": "kalman_convergence", "severity": "warning", "ref": "",
                               "value": None,
                               "message": "La estimación por máxima verosimilitud no convergió: "
                                          "interpreta el resultado con cautela."})
    if phi1 + phi2 > max_persistence - 0.01:
        out["notices"].append({"code": "kalman_persistent_cycle", "severity": "info", "ref": "D-26",
                               "value": float(phi1 + phi2),
                               "message": "La persistencia del ciclo (φ1+φ2) está en su cota "
                                          f"máxima ({max_persistence:g}): los datos sugieren un ciclo "
                                          "muy persistente y la separación entre potencial y gap es "
                                          "poco precisa."})
    return out
