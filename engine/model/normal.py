"""Distribución normal para las métricas de riesgo (hoja ampliada, filas 77–153; D-30).

Se implementa a mano, con el mismo algoritmo y el mismo orden de operaciones que
web/assets/js/engine/normal.js, para que la paridad JS ↔ Python sea exacta:
- cdf: serie de Marsaglia (2004), Φ(x) = ½ + φ(x)·(x + x³/3 + x⁵/15 + …), con todos los
  términos del mismo signo (sin cancelación); precisión ≈ 1e-15 para |x| < 8.
- inv_cdf: algoritmo AS241 de Wichura (1988), el mismo que usa statistics.NormalDist.
"""
from __future__ import annotations

import math

_SQRT2PI = math.sqrt(2.0 * math.pi)


def cdf(x: float, mu: float = 0.0, sigma: float = 1.0) -> float:
    """Φ((x − μ)/σ) = NORMDIST(x, μ, σ, TRUE) de Excel."""
    z = (x - mu) / sigma
    if z < -8.0:
        return 0.0
    if z > 8.0:
        return 1.0
    s, t, b, q = z, z, z, z * z
    i = 1.0
    while True:
        i += 2.0
        t = t * q / i
        b = s
        s = b + t
        if s == b:
            break
    return 0.5 + s * math.exp(-0.5 * q) / _SQRT2PI


def inv_cdf(p: float, mu: float = 0.0, sigma: float = 1.0) -> float:
    """Φ⁻¹(p) = NORMINV(p, μ, σ) de Excel (AS241)."""
    if not 0.0 < p < 1.0:
        raise ValueError("La probabilidad debe estar entre 0 y 1")
    q = p - 0.5
    if abs(q) <= 0.425:
        r = 0.180625 - q * q
        num = (((((((2.5090809287301226727e+3 * r + 3.3430575583588128105e+4) * r
                    + 6.7265770927008700853e+4) * r + 4.5921953931549871457e+4) * r
                  + 1.3731693765509461125e+4) * r + 1.9715909503065514427e+3) * r
                + 1.3314166789178437745e+2) * r + 3.3871328727963666080e+0) * q
        den = (((((((5.2264952788528545610e+3 * r + 2.8729085735721942674e+4) * r
                    + 3.9307895800092710610e+4) * r + 2.1213794301586595867e+4) * r
                  + 5.3941960214247511077e+3) * r + 6.8718700749205790830e+2) * r
                + 4.2313330701600911252e+1) * r + 1.0)
        return mu + (num / den) * sigma
    r = p if q <= 0.0 else 1.0 - p
    r = math.sqrt(-math.log(r))
    if r <= 5.0:
        r = r - 1.6
        num = (((((((7.7454501427834140764e-4 * r + 2.2723844989269184583e-2) * r
                    + 2.4178072517745061177e-1) * r + 1.2704582524523683826e+0) * r
                  + 3.6478483247632045623e+0) * r + 5.7694972214606914055e+0) * r
                + 4.6303378461565452959e+0) * r + 1.4234371107496835773e+0)
        den = (((((((1.0507500716444168432e-9 * r + 5.4759380849953449460e-4) * r
                    + 1.5198666563616457197e-2) * r + 1.4810397642748007459e-1) * r
                  + 6.8976733498510000455e-1) * r + 1.6763848301838038494e+0) * r
                + 2.0531916266377588219e+0) * r + 1.0)
    else:
        r = r - 5.0
        num = (((((((2.0103343992922881327e-7 * r + 2.7115555687434875782e-5) * r
                    + 1.2426609473880784386e-3) * r + 2.6532189526576123093e-2) * r
                  + 2.9656057182850489123e-1) * r + 1.7848265399172913358e+0) * r
                + 5.4637849111641143699e+0) * r + 6.6579046435011037772e+0)
        den = (((((((2.0442631033899397856e-15 * r + 1.4215117583164458887e-7) * r
                    + 1.8463183175100546818e-5) * r + 7.8686913114561325910e-4) * r
                  + 1.4875361290850614853e-2) * r + 1.3692988092273580531e-1) * r
                + 5.9983220655588793769e-1) * r + 1.0)
    x = num / den
    if q < 0.0:
        x = -x
    return mu + x * sigma
