"""Calibración de un país para las secciones 1–4 (D-25 generalizado por D-31, etapa 13.4).

    calibrate_country(meta, ds, spec=None) -> (preset, report)

``meta`` es country.json y ``ds`` la serie anual (engine.potential.data.Dataset). Mismo método
que la calibración de Bolivia (D-25); engine/tools/calibrate_bolivia.py es este módulo con los
textos propios de Bolivia (``spec``), y produce el mismo bolivia.json byte a byte:

  1. Largo plazo con DATOS: ratios medios de la demanda (últimos 15 años), α y δ de la PWT,
     L observado (último año), r̄ = media real de los últimos 20 años de la serie elegida en
     country.json (D-32: auto = política > pasiva > activa; implícita por ψ; manual); sin el
     campo, la tasa activa como en D-25.
  2. Y^P = mediana del potencial del último año observado (vía C: HP, función de producción y
     Kalman con o sin Phillips según el país).
  3. Corto plazo ESTIMADO por MCO sobre las ecuaciones del modelo (gap = media de HP y función
     de producción), con restricciones de signo: si una estimación tiene el signo equivocado,
     t < 1 o faltan datos, se usa el valor del paper y se explica por qué.
  4. Política monetaria: β del paper (supuesto) y π* del país (country.json).
Si falta una serie, el parámetro toma el valor del paper con la razón en "source": el preset se
genera siempre y el usuario ve qué se estimó y qué no.
"""
from __future__ import annotations

import json
import math

import numpy as np

from engine.model.steady_state import coherent_labor_calibration, open_steady_state
from engine.potential.api import run
from engine.potential.data import Dataset

from . import registry

MIN_OBS = 8                                   # observaciones mínimas de cada regresión


def preset_id_for(iso3: str) -> str:
    return "bolivia" if iso3 == "BOL" else f"country_{registry.check_iso3(iso3).lower()}"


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


def _first_token(v) -> str:
    return str(v).split()[0] if v not in (None, "") else ""


def _finite_range(x: np.ndarray, years: np.ndarray, lo=None, hi=None):
    ok = np.isfinite(x)
    if lo is not None:
        ok &= years >= lo
    if hi is not None:
        ok &= years <= hi
    idx = np.flatnonzero(ok)
    return (int(years[idx[0]]), int(years[idx[-1]])) if idx.size else None


# D-32: series de mercado para r̄ (columna, nombre) y orden de la opción automática
R_MARKET = {"policy": ("i_pol", "tasa de política monetaria (BIS)"),
            "deposit": ("i_pasiva", "tasa pasiva (depósitos)"),
            "lending": ("i", "tasa activa")}
R_BAR_LABEL = {"auto": "automática", "policy": "tasa de política", "deposit": "tasa pasiva",
               "lending": "tasa activa", "implied": "implícita por la inversión",
               "manual": "valor manual"}


def _psi_ss(r, alpha, tau, delta):
    """ψ de estado estacionario de la ec. 45: α(1 − τ)δ / (r̄ + δ)."""
    return alpha * (1 - tau) * delta / (r + delta) if r + delta > 0 else None


def rate_options(col: dict, yrs: np.ndarray, RS: tuple, alpha: float, tau: float,
                 delta: float, psi: float) -> dict:
    """r̄ de cada opción (D-32): media real (i − π) de cada serie en la muestra RS, la implícita
    por la inversión observada y la ψ de estado estacionario que implica cada una."""
    out = {}
    sel = (yrs >= RS[0]) & (yrs <= RS[1])
    for k, (c, _) in R_MARKET.items():
        r = (col[c] - col["pi"]) if (c in col and "pi" in col) else np.full(len(yrs), np.nan)
        n = int(np.isfinite(r[sel]).sum())
        v = float(np.nanmean(r[sel])) if n else None
        out[k] = {"value": v, "n": n, "sample": _finite_range(r, yrs, RS[0], RS[1]),
                  "psi_ss": _psi_ss(v, alpha, tau, delta) if v is not None else None}
    imp = alpha * (1 - tau) * delta / psi - delta if psi > 0 else None
    out["implied"] = {"value": imp, "n": None, "sample": None,
                      "psi_ss": psi if imp is not None else None}
    return out


def auto_rate_source(opts: dict) -> str | None:
    """Opción automática (D-32): política si tiene al menos MIN_OBS años; si no, pasiva; si no,
    activa. Si ninguna llega a MIN_OBS, la primera con algún dato; None si no hay ninguna."""
    for k in R_MARKET:
        if opts[k]["n"] >= MIN_OBS:
            return k
    return next((k for k in R_MARKET if opts[k]["n"]), None)


def market_series(meta: dict, ds: Dataset) -> str | None:
    """Serie de mercado del país para la vía B (D-32): la de r̄ si es una tasa de mercado con
    datos; con «automática», «implícita» o «manual» (o sin datos), la que elige la opción
    automática en los últimos 20 años con π. Sin el campo, la activa (D-25)."""
    yrs = np.floor(ds.t).astype(int)
    y = ds.columns.get("Y")
    last = int(yrs[np.isfinite(y)][-1]) if y is not None and np.isfinite(y).any() else int(yrs[-1])
    sel = (yrs >= last - 19) & (yrs <= last)
    pi = ds.columns.get("pi")
    n = {}
    for k, (c, _) in R_MARKET.items():
        if c in ds.columns and pi is not None:
            n[k] = {"n": int(np.isfinite((ds.columns[c] - pi)[sel]).sum())}
        else:
            n[k] = {"n": 0}
    req = meta.get("r_bar_source") or "lending"
    if req in R_MARKET and n[req]["n"]:
        return req
    return auto_rate_source(n)


def _series_for_request(ds: Dataset) -> dict:
    s = {"periodo": ds.periods}
    for c, x in ds.columns.items():
        s[c] = [float(v) if math.isfinite(v) else None for v in x]
    return s


def calibrate_country(meta: dict, ds: Dataset, spec: dict | None = None) -> tuple[dict, dict]:
    """Preset del país (formato de engine/calibrations/*.json) e informe de estimación."""
    spec = spec or {}
    if ds.frequency != "anual":
        raise ValueError("La calibración necesita la serie anual")
    iso3, name = meta["iso3"], meta["name"]
    units = (meta.get("currency") or {}).get("units") or "moneda local"
    col = ds.columns
    yrs = np.array([int(p) for p in ds.periods])
    if "Y_proyeccion" in col and np.any(col["Y_proyeccion"] == 1):
        raise ValueError("La calibración usa la serie sin proyecciones")
    a_sug = meta.get("alpha_suggested")
    if a_sug is None and ds.meta.get("alpha_sugerido"):
        a_sug = float(_first_token(ds.meta["alpha_sugerido"]))
    alpha = round(float(a_sug), 3) if a_sug is not None else 0.3
    kp = bool(meta.get("kalman_phillips", True))

    # ---------------------------------------------------------------- 2. potencial
    pot = run({"route": "C", "series": _series_for_request(ds), "meta": ds.meta,
               "methods": ["hp", "production", "kalman"], "alpha": alpha, "kalman_phillips": kp})
    per = [int(p) for p in pot["periods"]]
    ok_m = {m: r for m, r in pot["methods"].items() if "error" not in r}
    if not ok_m:
        raise ValueError("No se pudo estimar el PIB potencial con ningún método")
    last = {m: r["Y_P_last"] for m, r in ok_m.items()}
    Y_P = float(np.median(list(last.values())))
    last_year = max(int(r["last_period"]) for r in ok_m.values())
    gaps = [np.array([np.nan if g is None else g for g in ok_m[m]["gap"]], dtype=float)
            for m in ("hp", "production") if m in ok_m]
    gap = np.nanmean(np.vstack(gaps), axis=0) if len(gaps) > 1 else gaps[0]
    YP_series = np.array(pot["Y"]) / (1 + gap)
    pos = {y: k for k, y in enumerate(yrs)}

    def series(name):
        if name not in col:
            return np.full(len(per), np.nan)
        return np.array([col[name][pos[y]] for y in per])

    def lag(name):
        if name not in col:
            return np.full(len(per), np.nan)
        return np.array([col[name][pos[y] - 1] if pos[y] > 0 else np.nan for y in per])

    # ---------------------------------------------------------------- 1. largo plazo
    ratios = ("c_ratio", "g_ratio", "inv_ratio", "x_ratio", "im_ratio")
    if not all(r in col for r in ratios):
        raise ValueError("La calibración necesita los ratios de demanda (c, g, inv, x, im / PIB)")
    LR = tuple(spec["lr"]) if "lr" in spec else None
    if LR is None:
        rr = _finite_range(col["c_ratio"], yrs)
        if rr is None:
            raise ValueError("No hay ratios de demanda")
        LR = (max(rr[0], rr[1] - 14), rr[1])
    lr = (yrs >= LR[0]) & (yrs <= LR[1])
    mean = {k: float(np.nanmean(col[k][lr])) for k in ratios}
    c_lr, gamma, psi, x = mean["c_ratio"], mean["g_ratio"], mean["inv_ratio"], mean["x_ratio"]
    nx = 1.0 - c_lr - psi - gamma                       # D-12: nx residual
    im = x - nx
    tau = gamma                                         # presupuesto equilibrado (p. 34)
    d_rng = _finite_range(col["delta_pwt"], yrs, lo=LR[0]) if "delta_pwt" in col else None
    if d_rng:
        d_pwt = col["delta_pwt"][(yrs >= LR[0]) & np.isfinite(col["delta_pwt"])]
        delta, delta_st = float(np.mean(d_pwt)), "data"
        delta_src = f"Media {LR[0]}–{d_rng[1]} de la δ de PWT 11.0"
    else:
        delta, delta_st, delta_src = 0.05, "paper", "Sin δ de la PWT: valor del paper"
    l_rng = _finite_range(col["L"], yrs) if "L" in col else None
    if l_rng:
        L, L_st = float(col["L"][pos[l_rng[1]]]), "data"
        L_src = (f"Ocupados {l_rng[1]} (miles): población activa × (1 − desempleo), WDI")
    else:
        L, L_st, L_src = 145.0, "paper", "Sin serie de empleo: valor del paper (solo escala)"
    # tasas (D-32): r̄ según r_bar_source; sin el campo, la tasa activa como en D-25
    RS = tuple(spec["r_sample"]) if "r_sample" in spec else (last_year - 19, last_year)
    opts = rate_options(col, yrs, RS, alpha, tau, delta, psi)
    req = meta.get("r_bar_source") or "lending"
    used = req
    if req == "auto":
        used = auto_rate_source(opts)
    elif req in R_MARKET and not opts[req]["n"]:
        used = None                                       # la serie pedida no existe
    market = used if used in R_MARKET else auto_rate_source(opts)
    r_obs = (col[R_MARKET[market][0]] - col["pi"]) if market else np.full(len(yrs), np.nan)
    if used in R_MARKET:
        o = opts[used]
        r_bar, r_st = o["value"], "data"
        rr = o["sample"] if "r_sample" not in spec else RS
        r_src = (f"Media {rr[0]}–{rr[1]} de la tasa activa real (i − π), WDI; "
                 "i = tasa activa (D-25)" if used == "lending" else
                 f"Media {rr[0]}–{rr[1]} de la {R_MARKET[used][1]} real "
                 f"({R_MARKET[used][0]} − π; D-32)")
    elif used == "implied" and opts["implied"]["value"] is not None:
        r_bar, r_st = opts["implied"]["value"], "data"
        r_src = ("Implícita por la inversión observada (D-32): r̄ = α(1−τ)δ/ψ − δ (ec. 45) con "
                 f"ψ = {psi:.4f}, δ = {delta:.4f}, α = {alpha}, τ = {tau:.4f}")
    elif used == "manual" and meta.get("r_bar_manual") is not None:
        r_bar, r_st = float(meta["r_bar_manual"]), "assumed"
        r_src = "Valor escrito por el usuario al importar el país (D-32)"
    elif req == "lending" or req not in R_MARKET:
        r_bar, r_st, r_src = 0.02, "paper", "Sin tasa activa: valor del paper (r̄ = 2 %)" \
            if req == "lending" else "Sin tasas de interés: valor del paper (r̄ = 2 %)"
    else:
        r_bar, r_st = 0.02, "paper"
        r_src = f"Sin {R_MARKET[req][1]}: valor del paper (r̄ = 2 %)"

    # ---------------------------------------------------------------- 3. estimaciones
    if "est" in spec:
        EST = tuple(spec["est"])
    else:
        pf = ok_m.get("production")
        g0 = per[int(np.argmax(np.isfinite(np.array(pf["gap"], dtype=float))))] if pf else per[0]
        c_end = _finite_range(col["C"], yrs)[1] if "C" in col and _finite_range(col["C"], yrs) \
            else per[-1]
        EST = (g0, min(c_end, per[-1]))
    m = np.array([EST[0] <= y <= EST[1] for y in per])
    est, report = {}, {}

    def fit(key, y, X, names):
        """MCO sobre los años de la muestra con todos los datos; None si no hay bastantes."""
        X = X if X.ndim == 2 else X[:, None]
        ok = m & np.isfinite(y) & np.all(np.isfinite(X), axis=1)
        if ok.sum() < MIN_OBS:
            report[key] = {"n": int(ok.sum()), "error": "datos insuficientes"}
            return None
        yy = y[ok] - (y[ok].mean() if key not in ("phillips",) else 0.0)
        r = _ols(yy, X[ok], names)
        report[key] = r
        return r

    def dev(name):                                       # componente / Y^P (se centra en fit)
        return series(name) / YP_series

    q = series("q")
    report_c = fit("consumo", dev("C"), gap, ["gap"])
    report_im = fit("importaciones", dev("IM"), np.column_stack([gap, q]), ["gap", "q"])
    report_x = fit("exportaciones", dev("X"), q, ["q"])
    r_s = np.array([r_obs[pos[y]] for y in per])
    report_i = fit("inversion", dev("Itot"), np.column_stack([r_s - r_bar, gap]), ["r", "gap"])
    pi, pi_lag = series("pi"), lag("pi")
    S, S_lag = series("S"), lag("S")
    # math.log (no np.log) para reproducir exactamente la calibración de Bolivia (D-25)
    dS = np.array([math.log(a / b) if a > 0 and b > 0 else np.nan for a, b in zip(S, S_lag)])
    report_p = fit("phillips", pi - pi_lag, np.column_stack([gap, dS]), ["gap", "dS"])

    def choose(name, ols, coef, test, paper, why_paper, src_ok, missing):
        if ols is None:
            est[name] = {"value": paper, "status": "paper",
                         "source": f"paper: sin datos suficientes para estimarlo ({missing})"}
            return
        b = ols[coef]
        val = test[0](b)
        if test[1](b, val):
            est[name] = {"value": val, "status": "estimated", "source": src_ok(ols)}
        else:
            est[name] = {"value": paper, "status": "paper", "source": why_paper(ols)}

    extra = spec.get("paper_reasons", {})
    tau_sr = tau
    choose("sigma_cyc", report_c, "gap",
           (lambda b: 1 - b["coef"] / (1 - tau_sr), lambda b, v: 0 < v < 1 and b["t"] > 1), 0.7,
           lambda o: f"paper: la estimación de mpc(1−τ) = {_txt(o, 'gap')} no es válida",
           lambda o: f"MCO de C/Y^P sobre el gap (6b): mpc(1−τ) = {_txt(o, 'gap')}; "
                     "σ_cyc = 1 − b/(1−τ)", "consumo privado C")
    choose("im_cyc", report_im, "gap",
           (lambda b: b["coef"], lambda b, v: v > 0 and b["t"] > 1), 0.3,
           lambda o: f"paper (reconstruido): estimación no válida {_txt(o, 'gap')}",
           lambda o: f"MCO de IM/Y^P sobre gap y q (18): {_txt(o, 'gap')}",
           "importaciones IM y tipo de cambio real q")
    choose("eta_im", report_im, "q",
           (lambda b: b["coef"], lambda b, v: v < 0 and abs(b["t"]) > 1), -0.4,
           lambda o: f"paper (reconstruido): la estimación {_txt(o, 'q')} no tiene el signo de "
                     "(18) o no es significativa",
           lambda o: f"MCO de IM/Y^P sobre gap y q (18), D-03: {_txt(o, 'q')}",
           "importaciones IM y tipo de cambio real q")
    choose("eta_x", report_x, "q",
           (lambda b: b["coef"], lambda b, v: v > 0 and b["t"] > 1), 0.4,
           lambda o: f"paper (reconstruido): la estimación {_txt(o, 'q')} no tiene el signo de "
                     "(16) o no es significativa" + extra.get("eta_x", ""),
           lambda o: f"MCO de X/Y^P sobre q (16): {_txt(o, 'q')}",
           "exportaciones X y tipo de cambio real q")
    choose("phi_Ir", report_i, "r",
           (lambda b: b["coef"], lambda b, v: v < 0 and abs(b["t"]) > 1), -0.6,
           lambda o: f"paper: la estimación {_txt(o, 'r')} no tiene el signo de (7) o no es "
                     "significativa" + extra.get("phi_Ir", ""),
           lambda o: f"MCO de I/Y^P sobre r − r̄ y gap (7): {_txt(o, 'r')}",
           "inversión Itot y " + (R_MARKET[market][1] + f" {R_MARKET[market][0]}"
                                  if market and market != "lending" else "tasa activa i"))

    def eta_reason(o):
        b = o["gap"]
        lo, hi = b["coef"] - 2 * b["se"], b["coef"] + 2 * b["se"]
        return (f"Hoja Macronia de Tanner (economía emergente): la pendiente de Phillips estimada "
                f"1/η = {_txt(o, 'gap')} es plana y no significativa (IC 95 % ≈ [{lo:.2f}, "
                f"{hi:.2f}]); η = 5 (pendiente 0,2) es coherente con ella, mientras que el 0,7 del "
                "paper (pendiente 1,43) quedaría fuera del intervalo")
    choose("eta", report_p, "gap",
           (lambda b: 1 / b["coef"] if b["coef"] > 0 else float("inf"),
            lambda b, v: b["coef"] > 0 and b["t"] > 1), 5.0, eta_reason,
           lambda o: f"MCO de π − π_(t−1) sobre gap y Δln S (26): 1/η = {_txt(o, 'gap')}",
           "inflación pi y tipo de cambio S")
    if est["eta"]["status"] == "paper":
        est["eta"]["status"] = "macronia"
    choose("theta", report_p, "dS",
           (lambda b: b["coef"], lambda b, v: 0 < v < 1 and b["t"] > 1), 0.1,
           lambda o: f"paper (reconstruido): el traspaso {_txt(o, 'dS')} no es válido",
           lambda o: f"MCO de π − π_(t−1) sobre gap y Δln S (26): θ = {_txt(o, 'dS')}",
           "inflación pi y tipo de cambio S")

    # ---------------------------------------------------------------- 4. montaje del preset
    def P(value, status, source):
        return {"value": float(value), "status": status, "source": source}

    start = _first_token(ds.meta.get("inicio_sugerido")) or str(per[0])
    lr_src = f"WDI, media {LR[0]}–{LR[1]} ({{}}), paquete de país {iso3}, anual.csv"
    pi_star = spec.get("pi_star") or (
        P(meta["pi_star"], "assumed", "π* del país (country.json; sugerido al importar: "
          "inflación del WEO en el último año proyectado)") if meta.get("pi_star") is not None
        else P(0.03, "paper", "Sin π* del país: valor del paper"))
    betas = spec.get("betas") or {
        "beta_pi": P(1.5, "paper", "Supuesto: regla de Taylor estándar; valor del paper"),
        "beta_gap": P(0.5, "paper", "Supuesto: valor del paper (ver beta_pi)"),
        "beta_efp": P(1.0, "paper", "Supuesto: valor del paper; súbelo para representar más "
                                    "defensa del tipo de cambio"),
    }
    params = {
        "Y_P": P(Y_P, "potential", f"Mediana del PIB potencial de {last_year} ({units}): "
                 + ", ".join(f"{k} {v:,.0f}" for k, v in last.items())
                 + f"; vía C desde {start}, α = {alpha}, Kalman {'con' if kp else 'sin'} Phillips"),
        "c_lr": P(c_lr, "data", lr_src.format("consumo privado / PIB")),
        "gamma": P(gamma, "data", lr_src.format("consumo del gobierno / PIB")),
        "psi": P(psi, "data", lr_src.format("formación bruta de capital / PIB")),
        "x": P(x, "data", lr_src.format("exportaciones / PIB")),
        "nx": P(nx, "data", "D-12: nx = 1 − c − ψ − γ (residual)"),
        "im": P(im, "data", "D-12: im = x − nx (el WDI da " + f"{mean['im_ratio']:.4f}" + ")"),
        "tau": P(tau, "data", "γ = τ (presupuesto equilibrado, p. 34)"),
        "tau_cyc": P(tau, "data", "= τ"),
        "r_bar": P(r_bar, r_st, r_src),
        "pi_star": pi_star,
        **betas,
        "nu": P(0.03, "paper", "Valor del paper (no hay datos para estimarlo)"),
        **est,
        # largo plazo profundo (sección 3, vía A)
        "alpha": P(alpha, "data" if a_sug is not None else "paper",
                   spec.get("alpha_src") or ("1 − participación media del trabajo, PWT 11.0, "
                                             "1990–2023" if a_sug is not None
                                             else "Sin dato: valor del paper")),
        "delta": P(delta, delta_st, delta_src),
        "L": P(L, L_st, L_src),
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
    # avisos de la calibración (D-31): solo se añaden si hay alguno (Bolivia no tiene)
    warn = []
    implied = opts["implied"]["value"]
    hint = (f" Con la tasa implícita por la inversión (r̄ = {implied:.1%}) cuadraría (D-32)."
            if implied is not None and used != "implied" else "")
    if r_st == "data" and used in R_MARKET and not -0.02 <= r_bar <= 0.08:
        what = ("la tasa activa real media es inusual. Puede incluir un diferencial alto "
                "(crédito de consumo) o un periodo de inflación alta" if used == "lending"
                else f"la {R_MARKET[used][1]} real media es inusual (periodo de inflación alta "
                     "o de tasas reales negativas)")
        warn.append(f"r̄ = {r_bar:.1%}: {what}; revisa r̄ en la barra lateral (afecta al "
                    "capital de largo plazo)" + hint)
    if abs(ss.psi / psi - 1) > 0.5:
        warn.append(f"La inversión de estado estacionario (ψ = {ss.psi:.3f}) se aleja de la "
                    f"observada ({psi:.3f}): r̄, δ o α no son coherentes entre sí." + hint)
    if req == "auto" and used is None:
        warn.append("No hay ninguna tasa de interés con datos (política, pasiva ni activa): "
                    "r̄ toma el valor del paper (2 %) (D-32)")
    elif req not in ("lending", "auto") and used != req:
        warn.append(f"No hay datos para la opción de r̄ pedida ({R_BAR_LABEL[req]}): se usa "
                    + (R_BAR_LABEL[used] if used else "el valor del paper (2 %)") + " (D-32)")
    n_paper = sum(1 for e in est.values() if e["status"] != "estimated")
    if n_paper >= 4:
        warn.append(f"{n_paper} de {len(est)} parámetros de corto plazo no se pudieron estimar "
                    "y toman el valor del paper o de Macronia (ver «source»)")
    if warn:
        report["warnings"] = warn
    if not (spec.get("legacy_report") and req == "lending"):   # Bolivia: JSON idéntico (D-32)
        report["r_bar_source"] = {"requested": req, "used": used, "series": market}
        report["r_bar_options"] = opts
    mode = "fixed" if (meta.get("regime") or {}).get("current") == "fixed" else "flexible"
    preset = {
        "schema_version": 1, "id": spec.get("id") or preset_id_for(iso3),
        "label": spec.get("label") or f"{name} {last_year} (calibración propia, D-31)",
        "mode": mode, "labor_mode": "wage_equalization",
        # D-31: datos del país para la interfaz (unidades de los niveles, conversión a USD)
        "country": {"iso3": iso3, "name": name, "units": units,
                    "S_nominal": float(meta.get("S_nominal", 1.0))},
        "notes": spec.get("notes") or (
            f"Calibración de {name}: largo plazo con datos (WDI, PWT 11.0), Y^P = potencial "
            f"estimado (sección 5), corto plazo estimado por MCO {EST[0]}–{EST[1]} con "
            "restricciones de signo; los valores no estimables o rechazados son los del paper. "
            "Generado por engine/countries/calibrate.py (D-31)."),
        "data": {"dataset": spec.get("dataset") or f"countries/{iso3}/anual",
                 "fecha_descarga": ds.meta.get("fecha_descarga"),
                 "estimation_sample": list(EST), "long_run_sample": list(LR)},
        "estimation": json.loads(json.dumps(report)),
        "params": params,
        "reference": [],
        # cuentas satélite (etapa 11, D-30): solo el tipo de cambio es del país; el resto de
        # saldos iniciales son los de Macronia (sin datos de balanza ni de deuda)
        "accounts": {"S_prev": spec.get("S_prev") or P(
            meta.get("S_nominal", 1.0), "assumed",
            "Tipo de cambio nominal del país (country.json, S_nominal)")},
    }
    return preset, report


def options_from_preset(preset: dict, ds: Dataset) -> dict:
    """Tabla de opciones de r̄ (D-32) para un preset cuyo informe no la trae (Bolivia con la
    tasa activa): mismos parámetros de largo plazo y muestra de 20 años hasta el último año."""
    P = preset["params"]
    yrs = np.array([int(p) for p in ds.periods])
    ok = np.isfinite(ds.columns["Y"])
    last = int(yrs[ok][-1])
    return rate_options(ds.columns, yrs, (last - 19, last), P["alpha"]["value"],
                        P["tau"]["value"], P["delta"]["value"], P["psi"]["value"])


def calibration_text(preset: dict) -> str:
    return json.dumps(preset, ensure_ascii=False, indent=1) + "\n"


def calibration_dataset(meta: dict, files: dict[str, str]) -> Dataset:
    """Serie anual observada del paquete: la de por defecto si es anual y sin proyecciones;
    si no, la primera anual sin proyecciones."""
    from engine.potential.data import parse_csv
    names = [meta.get("default_dataset")] + sorted(n.rsplit(".", 1)[0] for n in files
                                                   if n.endswith(".csv"))
    for n in names:
        text = files.get(f"{n}.csv") if n else None
        if text is None:
            continue
        ds = parse_csv(text, f"countries/{meta.get('iso3', 'XXX')}/{n}")
        proj = ds.columns.get("Y_proyeccion")
        if ds.frequency == "anual" and (proj is None or not np.any(proj == 1)):
            return ds
    raise ValueError("El paquete no tiene una serie anual observada (sin proyecciones)")


def calibrate_files(meta: dict, files: dict[str, str]) -> tuple[dict, dict]:
    """Calibración de un borrador (área provisional) o de un paquete guardado."""
    return calibrate_country(meta, calibration_dataset(meta, files))


def calibrate_saved(iso3: str, write: bool = True) -> dict:
    """Calibra un país guardado y (por defecto) escribe su calibration.json."""
    meta = registry.read_country(iso3)
    d = registry.country_dir(iso3)
    files = {f.name: f.read_text(encoding="utf-8") for f in d.glob("*.csv")}
    if iso3 == "BOL":                          # Bolivia conserva sus textos propios (D-25)
        from engine.tools.calibrate_bolivia import calibrate
        preset, _ = calibrate()
    else:
        preset, _ = calibrate_files(meta, files)
    if write:
        registry.write_calibration(iso3, calibration_text(preset))
    return preset
