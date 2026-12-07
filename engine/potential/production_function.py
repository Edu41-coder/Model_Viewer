"""Vía C — función de producción Cobb-Douglas (sección 5; docs/model_spec.md §6).

    ln Y_t   = ln A_t + α ln K_t + (1−α) ln L_t         (misma tecnología que la ec. 36)
    ln A_t   = residuo de Solow (PTF)
    Y^P_t    = A^tend_t · K_t^α · (L^pot_t)^(1−α)

A^tend y L^pot se obtienen con el filtro HP. El capital se toma tal cual (el stock instalado
está en su nivel potencial). Si no hay serie de capital, se construye por inventario
permanente a partir de la inversión.
"""
from __future__ import annotations

import numpy as np

from .filters import hp_trend


def perpetual_inventory(inv: np.ndarray, delta_annual: float, per_year: int,
                        K0: float | None = None, n_growth: int = 5) -> np.ndarray:
    """K_{t+1} = (1−δ)K_t + I_t, con δ por periodo = 1−(1−δ_anual)^(1/per_year).

    K_0 por defecto con el método de Harberger: K_0 = I_0 / (g_I + δ), con g_I el crecimiento
    medio de la inversión en los primeros `n_growth` periodos (acotado a ≥ 0)."""
    if np.any(~np.isfinite(inv)) or np.any(inv <= 0):
        raise ValueError("La inversión debe ser positiva y sin huecos para el inventario permanente")
    d = 1.0 - (1.0 - delta_annual) ** (1.0 / per_year)
    if K0 is None:
        m = min(n_growth, len(inv) - 1)
        g = max((inv[m] / inv[0]) ** (1.0 / m) - 1.0, 0.0) if m > 0 else 0.0
        K0 = inv[0] / (g + d)
    K = np.empty(len(inv))
    K[0] = K0
    for t in range(1, len(inv)):
        K[t] = (1.0 - d) * K[t - 1] + inv[t - 1]
    return K


def production_function(Y: np.ndarray, L: np.ndarray, alpha: float, lam: float,
                        K: np.ndarray | None = None, I: np.ndarray | None = None,
                        delta: float = 0.05, per_year: int = 1,
                        L_pot: np.ndarray | None = None) -> dict:
    """Potencial por Cobb-Douglas. L_pot: empleo potencial dado (p. ej. población activa ×
    (1 − NAIRU)); si falta, se usa la tendencia HP del empleo."""
    if not 0.0 < alpha < 1.0:
        raise ValueError("α debe estar entre 0 y 1")
    capital_source = "serie"
    if K is None or not np.all(np.isfinite(K)):
        if I is None:
            raise ValueError("La función de producción necesita la serie de capital (K) "
                             "o la de inversión (I)")
        K = perpetual_inventory(I, delta, per_year)
        capital_source = "inventario permanente"
    if np.any(~np.isfinite(L)) or np.any(L <= 0):
        raise ValueError("El empleo (L) debe ser positivo y sin huecos")
    lnA = np.log(Y) - alpha * np.log(K) - (1 - alpha) * np.log(L)
    lnA_tr = hp_trend(lnA, lam)
    if L_pot is None:
        lnLp = hp_trend(np.log(L), lam)
        labor_source = "tendencia HP del empleo"
    else:
        lnLp = np.log(L_pot)
        labor_source = "empleo potencial dado"
    lnYp = lnA_tr + alpha * np.log(K) + (1 - alpha) * lnLp
    Yp = np.exp(lnYp)
    # contribuciones al crecimiento del potencial (log-diferencias, anualizadas)
    contrib = {
        "tfp": (np.diff(lnA_tr) * per_year).tolist(),
        "capital": (alpha * np.diff(np.log(K)) * per_year).tolist(),
        "labor": ((1 - alpha) * np.diff(lnLp) * per_year).tolist(),
    }
    contrib["total"] = (np.diff(lnYp) * per_year).tolist()
    return {"Y_P": Yp, "gap": Y / Yp - 1.0, "tfp": np.exp(lnA), "tfp_trend": np.exp(lnA_tr),
            "K": K, "L_pot": np.exp(lnLp), "growth_contrib": contrib,
            "capital_source": capital_source, "labor_source": labor_source, "alpha": alpha}
