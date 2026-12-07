"""Genera el conjunto SINTÉTICO de prueba para la sección 5 (PIB potencial):

    data/samples/synthetic_bolivia_like.csv          trimestral, 1995Q1–2026Q3
    data/samples/synthetic_bolivia_like_annual.csv   anual (agregado), 1995–2025

No son datos de Bolivia: solo imitan órdenes de magnitud (PIB a precios de 1990, crecimiento
≈ 4 %, caída de 2020, tipo de cambio fijo a 6,96 desde 2011 y flexible desde 2026T3) para
probar los métodos. Incluyen la "verdad" (Y_P_true, gap_true) con la que se generaron, para
comprobar qué método la recupera mejor. La interfaz los etiqueta siempre como SINTÉTICOS.

    .venv/bin/python -m engine.tools.make_synthetic
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "samples"
SEED = 2026
ALPHA = 0.3
DELTA = 0.05
KAPPA = 0.3            # π − π^e = κ·gap (fracciones)
COLUMNS = ("Y", "pi", "pi_e", "i", "efp", "ln_tt", "ss", "K", "I", "L", "S",
           "Y_P_true", "gap_true")


def _periods(y0: int, q0: int, y1: int, q1: int) -> list[str]:
    out, y, q = [], y0, q0
    while (y, q) <= (y1, q1):
        out.append(f"{y}Q{q}")
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def generate() -> tuple[list[str], dict[str, np.ndarray]]:
    rng = np.random.default_rng(SEED)
    per = _periods(1995, 1, 2026, 3)
    n = len(per)
    t = np.array([int(p[:4]) + (int(p[-1]) - 1) / 4 for p in per])
    d = 1 - (1 - DELTA) ** 0.25

    # ciclo AR(2) con la caída de 2020
    c = np.zeros(n)
    e = rng.normal(0, 0.004, n)
    for k in range(n):
        shock = -0.07 if per[k] == "2020Q2" else (0.03 if per[k] == "2020Q3" else 0.0)
        c[k] = (1.4 * c[k - 1] if k >= 1 else 0) - (0.5 * c[k - 2] if k >= 2 else 0) + e[k] + shock
    # tendencias: PTF (se frena tras 2014) y empleo potencial
    g_tfp = np.where(t < 2015, 0.010, 0.002) / 4
    lnA = np.cumsum(np.r_[0.0, g_tfp[1:]])
    g_L = np.linspace(0.026, 0.020, n) / 4
    lnLs = math.log(2500.0) + np.cumsum(np.r_[0.0, g_L[1:]])
    K0, Y0 = 50000.0, 5000.0
    lnA += math.log(Y0) - ALPHA * math.log(K0) - (1 - ALPHA) * lnLs[0]

    K, Ys, Y, L, I = (np.zeros(n) for _ in range(5))
    K[0] = K0
    for k in range(n):
        Ys[k] = math.exp(lnA[k] + ALPHA * math.log(K[k]) + (1 - ALPHA) * lnLs[k])
        Y[k] = Ys[k] * math.exp(c[k])
        L[k] = math.exp(lnLs[k] + 0.5 * c[k])
        I[k] = (0.17 + 0.5 * c[k]) * Y[k]
        if k + 1 < n:
            K[k + 1] = (1 - d) * K[k] + I[k]

    def ar1(phi, sd):
        x = np.zeros(n)
        z = rng.normal(0, sd, n)
        for k in range(1, n):
            x[k] = phi * x[k - 1] + z[k]
        return x

    pi_e = 0.04 + ar1(0.7, 0.002)
    gap = Y / Ys - 1
    pi = pi_e + KAPPA * gap + rng.normal(0, 0.004, n)
    i = 0.02 + pi_e + 1.5 * (pi - 0.04) + 0.5 * gap + rng.normal(0, 0.002, n)
    efp = ar1(0.8, 0.003)
    ln_tt = ar1(0.9, 0.03) - 0.15 * ((t >= 2015) & (t < 2017))
    S = np.where(t < 2011.75, 4.8 * (6.96 / 4.8) ** ((t - 1995) / 16.75),
                 np.where(t < 2026.5, 6.96, 12.5 + rng.uniform(-0.5, 0.5, n)))
    cols = {"Y": Y, "pi": pi, "pi_e": pi_e, "i": i, "efp": efp, "ln_tt": ln_tt,
            "ss": np.zeros(n), "K": K, "I": I, "L": L, "S": S, "Y_P_true": Ys, "gap_true": gap}
    return per, cols


def annualize(per: list[str], cols: dict[str, np.ndarray]) -> tuple[list[str], dict]:
    years = sorted({p[:4] for p in per})
    years = [y for y in years if sum(p.startswith(y) for p in per) == 4]
    out = {k: [] for k in COLUMNS}
    for y in years:
        idx = [k for k, p in enumerate(per) if p.startswith(y)]
        for k in ("Y", "I", "Y_P_true"):
            out[k].append(cols[k][idx].sum())
        for k in ("pi", "pi_e", "i", "efp", "ln_tt", "ss", "L", "S"):
            out[k].append(cols[k][idx].mean())
        out["K"].append(cols["K"][idx[0]])                 # stock al inicio del año
        out["gap_true"].append(out["Y"][-1] / out["Y_P_true"][-1] - 1)
    return years, {k: np.array(v) for k, v in out.items()}


def _header(freq: str) -> str:
    return "\n".join([
        "# titulo: Serie SINTÉTICA con órdenes de magnitud parecidos a Bolivia (NO son datos reales)",
        "# fuente: generada por engine/tools/make_synthetic.py (semilla 2026)",
        "# fecha_descarga: no aplica (sintética)",
        f"# frecuencia: {freq}",
        "# sintetico: si",
        "# rupturas: 2011Q4, 2026Q3" if freq == "trimestral" else "# rupturas: 2012, 2026",
        "# unidades: Y, I, Y_P_true en millones de Bs de 1990 por periodo; K en millones de Bs "
        "de 1990; L en miles de ocupados; pi, pi_e, i en fracción anual; efp, ln_tt, gap_true "
        "en fracción; S en Bs/USD",
        "# nota: las rupturas siguen las fechas reales del régimen cambiario (fijo desde nov. "
        "2011, flexible desde el 29-jun-2026), pero la serie es inventada. Y_P_true y "
        "gap_true son la verdad con la que se generó.",
    ])


def _write(path: Path, per: list[str], cols: dict, freq: str) -> None:
    lines = [_header(freq), "periodo," + ",".join(COLUMNS)]
    for k, p in enumerate(per):
        lines.append(p + "," + ",".join(f"{cols[c][k]:.10g}" for c in COLUMNS))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    per, cols = generate()
    _write(OUT / "synthetic_bolivia_like.csv", per, cols, "trimestral")
    years, acols = annualize(per, cols)
    _write(OUT / "synthetic_bolivia_like_annual.csv", years, acols, "anual")
    print(f"escritos {len(per)} trimestres y {len(years)} años en {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
