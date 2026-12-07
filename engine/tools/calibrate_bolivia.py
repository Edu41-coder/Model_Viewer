"""Calibración del preset "bolivia" (engine/calibrations/bolivia.json) — D-25.

    .venv/bin/python -m engine.tools.calibrate_bolivia            escribe el JSON
    .venv/bin/python -m engine.tools.calibrate_bolivia --check    comprueba sin escribir
    .venv/bin/python -m engine.tools.calibrate_bolivia --report   imprime el informe

Principios (D-25):
  1. Largo plazo con DATOS: ratios medios de la demanda (WDI), α de PWT, δ de PWT, L observado.
  2. Y^P con el PIB POTENCIAL estimado (sección 5): mediana de HP, función de producción y
     Kalman sin Phillips en el último año observado.
  3. Corto plazo ESTIMADO por MCO con datos anuales 1991–2024 sobre las propias ecuaciones del
     modelo (gap = media de HP y función de producción), con restricciones de signo: si una
     estimación tiene el signo equivocado o t < 1, se usa el valor del paper y se documenta.
  4. Política monetaria: el BCB no ha seguido una regla de Taylor (tipo fijo 2011–2026), así que
     β_π, β_gap y β_efp son los del paper (supuesto) y π* es el ancla de medio plazo del WEO.
Todo queda en el campo "source" de cada parámetro, con coeficiente, error típico, t y muestra.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from engine.model.params import params_from_preset
from engine.model.steady_state import coherent_labor_calibration, open_steady_state
from engine.potential.api import run
from engine.potential.data import load_dataset

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "engine" / "calibrations" / "bolivia.json"
DATASET = "bolivia/bolivia_anual"
EST = (1991, 2024)          # muestra de estimación (empleo desde 1991; demanda hasta 2024)
LR = (2010, 2024)           # medias de largo plazo (régimen de tipo fijo, economía actual)


def _ols(y: np.ndarray, X: np.ndarray, names: list[str]) -> dict:
    X = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    s2 = resid @ resid / (n - k)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    r2 = 1 - resid @ resid / np.sum((y - y.mean()) ** 2)
    return {"n": n, "r2": float(r2),
            **{nm: {"coef": float(b), "se": float(e), "t": float(b / e)}
               for nm, b, e in zip(["const"] + names, beta, se)}}


def _txt(est: dict, name: str) -> str:
    e = est[name]
    return f"{e['coef']:.4f} (e.t. {e['se']:.4f}; t = {e['t']:.2f}; n = {est['n']}; R² = {est['r2']:.2f})"


def calibrate() -> tuple[dict, dict]:
    ds = load_dataset(DATASET)
    alpha = round(float(ds.meta["alpha_sugerido"].split()[0]), 3)
    yrs = np.array([int(p) for p in ds.periods])
    col = ds.columns

    # ---------------------------------------------------------------- 2. potencial
    pot = run({"route": "C", "dataset": DATASET, "methods": ["hp", "production", "kalman"],
               "alpha": alpha, "kalman_phillips": False})
    per = [int(p) for p in pot["periods"]]
    last = {m: r["Y_P_last"] for m, r in pot["methods"].items()}
    Y_P = float(np.median(list(last.values())))
    gap_hp = np.array(pot["methods"]["hp"]["gap"], dtype=float)
    gap_pf = np.array([np.nan if g is None else g for g in pot["methods"]["production"]["gap"]])
    gap = np.nanmean(np.vstack([gap_hp, gap_pf]), axis=0)
    YP_series = np.array(pot["Y"]) / (1 + gap)
    idx = {y: k for k, y in enumerate(per)}

    def series(name):
        return np.array([col[name][list(yrs).index(y)] for y in per])

    # ---------------------------------------------------------------- 1. largo plazo
    lr = (yrs >= LR[0]) & (yrs <= LR[1])
    mean = {k: float(np.nanmean(col[k][lr])) for k in ("c_ratio", "g_ratio", "inv_ratio",
                                                       "x_ratio", "im_ratio")}
    c_lr, gamma, psi, x = mean["c_ratio"], mean["g_ratio"], mean["inv_ratio"], mean["x_ratio"]
    nx = 1.0 - c_lr - psi - gamma                       # D-12: nx residual
    im = x - nx
    tau = gamma                                         # presupuesto equilibrado (p. 34)
    d_pwt = col["delta_pwt"][(yrs >= LR[0]) & np.isfinite(col["delta_pwt"])]
    delta = float(np.mean(d_pwt))
    L = float(col["L"][-1])
    # tasas: i = tasa activa (D-25), r = i − π
    sel = (yrs >= 2006) & (yrs <= 2025)
    r_obs = col["i"] - col["pi"]
    r_bar = float(np.nanmean(r_obs[sel]))

    # ---------------------------------------------------------------- 3. estimaciones
    m = np.array([EST[0] <= y <= EST[1] for y in per])
    g = gap[m]
    est, report = {}, {}

    def dev(name):                                       # componente / Y^P, en desviación
        v = series(name)[m] / YP_series[m]
        return v - v.mean()

    q = series("q")[m]
    tau_sr = tau
    # consumo: C/Y^P = mpc(1−τ)·gap + ...   (6b)
    report["consumo"] = ols_c = _ols(dev("C"), g[:, None], ["gap"])
    # importaciones: IM/Y^P = im_cyc·gap + η_im·q + ...   (18), D-03 (rpim ≈ q)
    report["importaciones"] = ols_im = _ols(dev("IM"), np.column_stack([g, q]), ["gap", "q"])
    # exportaciones: X/Y^P = η_x·q + ...   (16) (rpx ≈ q; ln TT solo desde 2005)
    report["exportaciones"] = ols_x = _ols(dev("X"), q[:, None], ["q"])
    # inversión: I/Y^P = φ_Ir(r − r̄) + φ_Icyc·gap + ...   (7), con control del acelerador
    r_s = np.array([r_obs[list(yrs).index(y)] for y in per])[m]
    report["inversion"] = ols_i = _ols(dev("Itot"), np.column_stack([r_s - r_bar, g]),
                                       ["r", "gap"])
    # Phillips: π_t − π_{t−1} = gap/η + θ·Δln S + ...   (26), efp ≈ depreciación nominal
    pi = series("pi")
    pi_lag = np.array([col["pi"][list(yrs).index(y) - 1] for y in per])
    dS = np.array([math.log(col["S"][list(yrs).index(y)] / col["S"][list(yrs).index(y) - 1])
                   for y in per])
    report["phillips"] = ols_p = _ols((pi - pi_lag)[m], np.column_stack([g, dS[m]]),
                                      ["gap", "dS"])

    def choose(name, value, ok, paper, why_paper, src_ok):
        if ok:
            est[name] = {"value": value, "status": "estimated", "source": src_ok}
        else:
            est[name] = {"value": paper, "status": "paper", "source": why_paper}

    b = ols_c["gap"]
    sig = 1 - b["coef"] / (1 - tau_sr)
    choose("sigma_cyc", sig, 0 < sig < 1 and b["t"] > 1, 0.7,
           f"paper: la estimación de mpc(1−τ) = {_txt(ols_c, 'gap')} no es válida",
           f"MCO de C/Y^P sobre el gap (6b): mpc(1−τ) = {_txt(ols_c, 'gap')}; σ_cyc = 1 − b/(1−τ)")
    b = ols_im["gap"]
    choose("im_cyc", b["coef"], b["coef"] > 0 and b["t"] > 1, 0.3,
           f"paper (reconstruido): estimación no válida {_txt(ols_im, 'gap')}",
           f"MCO de IM/Y^P sobre gap y q (18): {_txt(ols_im, 'gap')}")
    b = ols_im["q"]
    choose("eta_im", b["coef"], b["coef"] < 0 and abs(b["t"]) > 1, -0.4,
           f"paper (reconstruido): la estimación {_txt(ols_im, 'q')} no tiene el signo de (18) "
           "o no es significativa",
           f"MCO de IM/Y^P sobre gap y q (18), D-03: {_txt(ols_im, 'q')}")
    b = ols_x["q"]
    choose("eta_x", b["coef"], b["coef"] > 0 and b["t"] > 1, 0.4,
           f"paper (reconstruido): la estimación {_txt(ols_x, 'q')} no tiene el signo de (16) "
           "o no es significativa (exportaciones dominadas por gas y minerales, poco sensibles "
           "al tipo de cambio real)",
           f"MCO de X/Y^P sobre q (16): {_txt(ols_x, 'q')}")
    b = ols_i["r"]
    choose("phi_Ir", b["coef"], b["coef"] < 0 and abs(b["t"]) > 1, -0.6,
           f"paper: la estimación {_txt(ols_i, 'r')} no tiene el signo de (7) o no es "
           "significativa (inversión pública dominante, crédito dirigido)",
           f"MCO de I/Y^P sobre r − r̄ y gap (7): {_txt(ols_i, 'r')}")
    b = ols_p["gap"]
    eta_est = 1 / b["coef"] if b["coef"] > 0 else float("inf")
    lo, hi = b["coef"] - 2 * b["se"], b["coef"] + 2 * b["se"]
    choose("eta", eta_est, b["coef"] > 0 and b["t"] > 1, 5.0,
           f"Hoja Macronia de Tanner (economía emergente): la pendiente de Phillips estimada "
           f"1/η = {_txt(ols_p, 'gap')} es plana y no significativa (IC 95 % ≈ [{lo:.2f}, "
           f"{hi:.2f}]); η = 5 (pendiente 0,2) es coherente con ella, mientras que el 0,7 del "
           "paper (pendiente 1,43) quedaría fuera del intervalo",
           f"MCO de π − π_(t−1) sobre gap y Δln S (26): 1/η = {_txt(ols_p, 'gap')}")
    if est["eta"]["status"] == "paper":
        est["eta"]["status"] = "macronia"
    b = ols_p["dS"]
    choose("theta", b["coef"], 0 < b["coef"] < 1 and b["t"] > 1, 0.1,
           f"paper (reconstruido): el traspaso {_txt(ols_p, 'dS')} no es válido",
           f"MCO de π − π_(t−1) sobre gap y Δln S (26): θ = {_txt(ols_p, 'dS')}")

    # ---------------------------------------------------------------- 4. montaje del preset
    def P(value, status, source):
        return {"value": float(value), "status": status, "source": source}

    lr_src = f"WDI, media {LR[0]}–{LR[1]} ({{}}), data/bolivia/bolivia_anual.csv"
    params = {
        "Y_P": P(Y_P, "potential", "Mediana del PIB potencial de 2025 (millones de Bs de 2017): "
                 + ", ".join(f"{k} {v:,.0f}" for k, v in last.items())
                 + f"; vía C desde 1990, α = {alpha}, Kalman sin Phillips"),
        "c_lr": P(c_lr, "data", lr_src.format("consumo privado / PIB")),
        "gamma": P(gamma, "data", lr_src.format("consumo del gobierno / PIB")),
        "psi": P(psi, "data", lr_src.format("formación bruta de capital / PIB")),
        "x": P(x, "data", lr_src.format("exportaciones / PIB")),
        "nx": P(nx, "data", "D-12: nx = 1 − c − ψ − γ (residual)"),
        "im": P(im, "data", "D-12: im = x − nx (el WDI da " + f"{mean['im_ratio']:.4f}" + ")"),
        "tau": P(tau, "data", "γ = τ (presupuesto equilibrado, p. 34)"),
        "tau_cyc": P(tau, "data", "= τ"),
        "r_bar": P(r_bar, "data", "Media 2006–2025 de la tasa activa real (i − π), WDI; "
                   "i = tasa activa (D-25)"),
        "pi_star": P(0.05, "assumed", "Ancla de medio plazo: inflación del WEO (oct-2026) para "
                     "2031 = 5 %; el BCB no tiene meta formal"),
        "beta_pi": P(1.5, "paper", "Supuesto: el BCB no siguió una regla de Taylor (tipo fijo "
                     "2011–2026); valor del paper"),
        "beta_gap": P(0.5, "paper", "Supuesto: valor del paper (ver beta_pi)"),
        "beta_efp": P(1.0, "paper", "Supuesto: flotación sin intervención declarada por el BCB "
                      "desde el 29-jun-2026 (D-14); súbelo para representar más defensa"),
        "nu": P(0.03, "paper", "Valor del paper (no hay datos para estimarlo)"),
        **est,
        # largo plazo profundo (sección 3, vía A)
        "alpha": P(alpha, "data", "1 − participación media del trabajo, PWT 11.0, 1990–2023"),
        "delta": P(delta, "data", f"Media {LR[0]}–2023 de la δ de PWT 11.0"),
        "L": P(L, "data", "Ocupados 2025 (miles): población activa × (1 − desempleo), WDI"),
        "P_X": P(1.0, "default", "Normalización"),
    }
    cal = coherent_labor_calibration(Y_P, x, 1.0, L, alpha, tau, r_bar, delta)
    for k in ("A_N", "A_X", "L_N"):
        params[k] = P(cal[k], "coherent", "D-17: igualación salarial que reproduce Y^P y x")
    ss = open_steady_state(cal["A_N"], cal["A_X"], 1.0, L, alpha, tau, r_bar, delta,
                           L_N=cal["L_N"])
    params["K_SS"] = P(ss.K, "coherent", "K de estado estacionario (ec. 45) con estos parámetros")
    report["steady_state_psi"] = ss.psi
    report["r_bar_for_data_psi"] = alpha * (1 - tau) * delta / psi - delta
    report["potential_last"] = last
    preset = {
        "schema_version": 1, "id": "bolivia",
        "label": "Bolivia 2025 (calibración propia, D-25)",
        "mode": "flexible", "labor_mode": "wage_equalization",
        "notes": ("Calibración de Bolivia: largo plazo con datos (WDI, PWT 11.0), Y^P = potencial "
                  "estimado (sección 5), corto plazo estimado por MCO 1991–2024 con restricciones "
                  "de signo; los valores no estimables o rechazados son los del paper. "
                  "Generado por engine/tools/calibrate_bolivia.py."),
        "data": {"dataset": DATASET, "fecha_descarga": ds.meta.get("fecha_descarga"),
                 "estimation_sample": list(EST), "long_run_sample": list(LR)},
        "estimation": report_clean(report),
        "params": params,
        "reference": [],
        # cuentas satélite (etapa 11, D-30): solo el tipo de cambio es de Bolivia; el resto
        # de saldos iniciales son los de Macronia (sin datos de balanza ni de deuda aún)
        "accounts": {"S_prev": P(12.5, "assumed", "Tipo de cambio de referencia del régimen "
                                 "flexible (≈ 12–13 Bs/USD, dic-2026); = S_nominal")},
    }
    return preset, report


def report_clean(rep: dict) -> dict:
    return json.loads(json.dumps(rep))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine.tools.calibrate_bolivia")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args(argv)
    preset, rep = calibrate()
    text = json.dumps(preset, ensure_ascii=False, indent=1) + "\n"
    if a.report:
        for k, e in preset["params"].items():
            print(f"{k:10s} {e['value']:>14.6g}  {e['status']:10s} {e['source'][:110]}")
        print("ψ de estado estacionario:", round(rep["steady_state_psi"], 4),
              "| r̄ que haría ψ = dato:", round(rep["r_bar_for_data_psi"], 4))
    if a.check:
        same = OUT.is_file() and OUT.read_text(encoding="utf-8") == text
        print("bolivia.json:", "al día" if same else "DESACTUALIZADO")
        return 0 if same else 1
    if not a.report:
        OUT.write_text(text, encoding="utf-8")
        print(f"escrito {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
