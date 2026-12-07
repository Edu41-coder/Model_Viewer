"""Vía C estadística (sección 5): filtro HP y tendencias lineal y log-lineal, con rupturas.

Todas las funciones trabajan sobre arrays sin huecos (ver data.contiguous) y devuelven el
potencial en niveles y el gap = Y/Y^P − 1 (fracción decimal, D-08).
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

DEFAULT_LAMBDA = {"anual": 100.0, "trimestral": 1600.0}


def hp_trend(x: np.ndarray, lam: float) -> np.ndarray:
    """Filtro de Hodrick-Prescott: min Σ(x−τ)² + λ Σ(Δ²τ)²  ⇒  (I + λ D'D) τ = x."""
    n = len(x)
    if n < 4:
        raise ValueError("El filtro HP necesita al menos 4 observaciones")
    if lam < 0:
        raise ValueError("λ debe ser ≥ 0")
    D = sparse.diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2],
                     shape=(n - 2, n))
    A = sparse.eye(n, format="csc") + lam * (D.T @ D).tocsc()
    return spsolve(A, x)


def _gap(y, yp):
    return y / yp - 1.0


def hp_filter(y: np.ndarray, lam: float) -> dict:
    """HP sobre ln Y. Y^P = exp(τ)."""
    yp = np.exp(hp_trend(np.log(y), lam))
    return {"Y_P": yp, "gap": _gap(y, yp), "lambda": lam}


def _design(t: np.ndarray, breaks: list[float], break_type: str) -> np.ndarray:
    cols = [np.ones_like(t), t - t[0]]
    for b in breaks:
        if not (t[0] < b <= t[-1]):
            continue
        step = (t >= b - 1e-9).astype(float)
        if break_type in ("level", "both"):
            cols.append(step)
        if break_type in ("slope", "both"):
            cols.append(step * (t - b))
    return np.column_stack(cols)


def trend(y: np.ndarray, t: np.ndarray, kind: str = "loglinear", breaks: list[float] = (),
          break_type: str = "none") -> dict:
    """Tendencia determinista por MCO. kind: "linear" (Y en niveles) o "loglinear" (ln Y).
    break_type: "none", "level", "slope" o "both" (ruptura de nivel y/o pendiente)."""
    if kind not in ("linear", "loglinear"):
        raise ValueError(f"Tipo de tendencia desconocido: {kind!r}")
    if break_type not in ("none", "level", "slope", "both"):
        raise ValueError(f"Tipo de ruptura desconocido: {break_type!r}")
    X = _design(t, list(breaks) if break_type != "none" else [], break_type)
    z = np.log(y) if kind == "loglinear" else y
    beta, *_ = np.linalg.lstsq(X, z, rcond=None)
    fit = X @ beta
    yp = np.exp(fit) if kind == "loglinear" else fit
    return {"Y_P": yp, "gap": _gap(y, yp), "coef": beta.tolist(), "kind": kind,
            "break_type": break_type}


def break_flags(t: np.ndarray, breaks: list[float], window_years: float = 2.0) -> np.ndarray:
    """Observaciones a menos de `window_years` de una ruptura (los filtros pueden sesgarse)."""
    flag = np.zeros(len(t), dtype=bool)
    for b in breaks:
        flag |= np.abs(t - b) < window_years - 1e-9
    return flag


def hp_lambda_sensitivity(y: np.ndarray, lambdas: list[float]) -> dict:
    """Gap del último periodo y serie de gaps para varios λ (gráfico de sensibilidad)."""
    out = {"lambda": list(lambdas), "gap_last": [], "Y_P_last": [], "gap": []}
    for lam in lambdas:
        r = hp_filter(y, lam)
        out["gap_last"].append(float(r["gap"][-1]))
        out["Y_P_last"].append(float(r["Y_P"][-1]))
        out["gap"].append(r["gap"].tolist())
    return out
