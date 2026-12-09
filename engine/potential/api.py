"""Punto de entrada de la sección 5 (PIB potencial): run(request) → dict JSON-serializable.

Lo usa `engine.cli potential` (y, a través de él, web/api/potential.php). Peticiones:

  {"route": "datasets"}
  {"route": "A", "preset": "paper_open", "deep": {...}}                     vía estructural
  {"route": "B", "preset": "paper_open", "mode": "flexible", "params": {...},
   "observed": {"Y": .., "pi": .., "i": .., ...}}                            inversión del modelo
  {"route": "B", ..., "dataset": "samples/...", "period": "2024Q4"}           ídem, desde una serie
  {"route": "C", "dataset": "samples/..." | "series": {...},
   "methods": ["hp", "linear", "loglinear", "production", "kalman"],
   "hp_lambda": 1600, "trend_breaks": "none"|"level"|"slope"|"both", "alpha": 0.3,
   "delta": 0.05, "start": "2000Q1", "end": "2026Q3", "lambdas": [...],
   "kalman_phillips": true}                                                   vía estadística

Si la petición no trae "start", se usa "inicio_sugerido" de la cabecera del CSV (si existe), y
si no trae "kalman_phillips", se usa "kalman_phillips" de la cabecera (por defecto, sí).

Todos los Y^P "para los modelos" (to_params.Y_P) se expresan en el nivel ANUAL: con datos
trimestrales se multiplica el último potencial trimestral por 4 (D-21).
"""
from __future__ import annotations

import math

import numpy as np

from engine.model.params import Params, load_preset, params_from_preset

from . import filters
from .data import Dataset, contiguous, dataset_from_request, list_datasets, load_dataset, parse_period
from .inversion import OBS_KEYS, invert_model
from .production_function import production_function
from .structural import OPEN_DEEP, CLOSED_DEEP, deep_params_from_preset, structural_potential

METHODS = ("hp", "linear", "loglinear", "production", "kalman")
METHOD_LABELS = {"hp": "Filtro HP", "linear": "Tendencia lineal",
                 "loglinear": "Tendencia log-lineal", "production": "Función de producción",
                 "kalman": "Filtro de Kalman (componentes no observados)"}


def _clean(obj):
    """numpy → listas/flotantes; NaN/inf → None (JSON estricto)."""
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _clean(obj.tolist())
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return f if math.isfinite(f) else None
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


# --------------------------------------------------------------------------- vía A

def route_a(req: dict) -> dict:
    economy, deep = deep_params_from_preset(req.get("preset", "paper_open"))
    allowed = set(CLOSED_DEEP if economy == "closed" else OPEN_DEEP) | {"L_N", "labor_mode"}
    extra = req.get("deep") or {}
    unknown = set(extra) - allowed
    if unknown:
        raise KeyError(f"Parámetros profundos desconocidos: {sorted(unknown)}")
    deep.update(extra)
    return structural_potential(economy, deep)


# --------------------------------------------------------------------------- vía B

def _model_params(req: dict) -> tuple[Params, str]:
    preset = req.get("preset", "paper_open")
    p = params_from_preset(preset, **(req.get("params") or {}))
    return p, req.get("mode") or load_preset(preset)["mode"]


def _rate_series(ds: Dataset) -> tuple[str | None, list[str]]:
    """D-32: serie de la tasa i para la regla de Taylor. En un paquete de país, la misma que su
    r̄ (country.json, r_bar_source); en los demás conjuntos, la columna i. Devuelve la serie
    preferida y el orden de respaldo (si falta el dato de ese periodo)."""
    from engine.countries import registry
    from engine.countries.calibrate import R_MARKET, market_series
    order = list(R_MARKET)                               # política, pasiva, activa
    c = ds.country
    if not c:
        return "lending", ["lending"]
    try:
        meta = registry.read_country(c["iso3"])
    except (ValueError, OSError):
        return "lending", ["lending"]
    first = market_series(meta, ds) or "lending"
    return first, [first] + [k for k in order if k != first]


def _obs_from_dataset(ds: Dataset, period: str) -> dict:
    from engine.countries.calibrate import R_MARKET
    period = period.strip().upper()
    if period not in ds.periods:
        raise KeyError(f"Periodo {period!r} fuera de la serie ({ds.periods[0]}–{ds.periods[-1]})")
    k = ds.periods.index(period)
    obs = {}
    for name in OBS_KEYS:
        if name in ds.columns and math.isfinite(ds.columns[name][k]):
            obs[name] = float(ds.columns[name][k])
    # D-32: i (y su valor anterior) de la serie del país; si falta ese periodo, la siguiente
    want, order = _rate_series(ds)
    obs.pop("i", None)
    for key in order:
        col = ds.columns.get(R_MARKET[key][0])
        if col is not None and math.isfinite(col[k]):
            obs["i"] = float(col[k])
            obs["_i_series"] = {"series": key, "column": R_MARKET[key][0],
                                "label": R_MARKET[key][1], "preferred": want}
            if "i_prev" not in obs and k > 0 and math.isfinite(col[k - 1]):
                obs["i_prev"] = float(col[k - 1])
            break
    # sin π^e observada: expectativas adaptativas (π del periodo anterior), como en el Kalman
    if "pi_e" not in obs and "pi" in ds.columns and k > 0 and math.isfinite(ds.columns["pi"][k - 1]):
        obs["pi_e"] = float(ds.columns["pi"][k - 1])
        obs["_pi_e_source"] = "adaptativa"
    return obs


def route_b(req: dict) -> dict:
    p, mode = _model_params(req)
    obs = dict(req.get("observed") or {})
    per_year, source = 1, "manual"
    if req.get("dataset") or req.get("series"):
        ds = dataset_from_request(req)
        obs = {**_obs_from_dataset(ds, req.get("period") or ds.periods[-1]), **obs}
        per_year, source = ds.per_year, ds.describe()
    pi_e_src = obs.pop("_pi_e_source", None)
    i_src = obs.pop("_i_series", None)
    if i_src and "i" in (req.get("observed") or {}):
        i_src = None                                  # i escrito a mano: manda el usuario
    res = invert_model(p, mode, obs)
    res["source"] = source
    if i_src:
        res["i_series"] = i_src
        if i_src["series"] != i_src["preferred"]:
            from engine.countries.calibrate import R_MARKET
            res["notices"].append({
                "code": "i_series_fallback", "severity": "warning", "ref": "D-32",
                "message": f"La serie no trae la {R_MARKET[i_src['preferred']][1]} en ese "
                           f"periodo: la regla de Taylor usa la {i_src['label']}."})
        elif i_src["series"] != "lending":
            res["notices"].append({
                "code": "i_series", "severity": "info", "ref": "D-32",
                "message": f"La tasa i de la regla de Taylor es la {i_src['label']} "
                           f"(columna {i_src['column']}), la misma que fija r̄ en la "
                           "calibración del país."})
    if pi_e_src:
        res["notices"].append({"code": "pi_e_adaptive", "severity": "info", "ref": "D-25",
                               "value": obs["pi_e"],
                               "message": "La serie no trae expectativas de inflación: se usa la "
                                          "inflación del periodo anterior (expectativas "
                                          "adaptativas). Puedes escribir otro valor."})
    res["to_params"] = {"Y_P": res["Y_P"] * per_year}
    return res


# --------------------------------------------------------------------------- vía C

def _window(ds: Dataset, req: dict) -> slice:
    sl = contiguous(ds.columns["Y"], "Y")
    a, b = sl.start, sl.stop
    start = req.get("start") or ds.meta.get("inicio_sugerido")
    if start:
        t0, _ = parse_period(start.split()[0])
        a = max(a, int(np.searchsorted(ds.t, t0 - 1e-9)))
    if req.get("end"):
        t1, _ = parse_period(req["end"])
        b = min(b, int(np.searchsorted(ds.t, t1 + 1e-9)))
    if b - a < 8:
        raise ValueError("Se necesitan al menos 8 observaciones en el periodo elegido")
    return slice(a, b)


def _alpha(req: dict, ds) -> float:
    """α de la función de producción: el de la petición; si no, "alpha_sugerido" de la cabecera
    del CSV (Bolivia: 1 − participación laboral de la PWT); si no, 0,3 como en el paper."""
    if req.get("alpha") not in (None, ""):
        return float(req["alpha"])
    sug = ds.meta.get("alpha_sugerido") if ds is not None else None
    return float(sug.split()[0]) if sug else 0.3


def _production(Y: np.ndarray, col: dict, req: dict, lam: float, per_year: int,
                ds=None) -> dict:
    """Función de producción sobre el último tramo con Y, L y K (o I) completos; fuera de
    ese tramo el potencial queda vacío (NaN → null). Ej.: el empleo de Bolivia empieza en 1991."""
    if "L" not in col:
        raise ValueError("Falta la serie de empleo L")
    cap = "K" if "K" in col else ("I" if "I" in col else None)
    if cap is None:
        raise ValueError("La función de producción necesita la serie de capital (K) "
                         "o la de inversión (I)")
    ok = np.isfinite(Y) & np.isfinite(col["L"]) & np.isfinite(col[cap])
    if "L_pot" in col:
        ok &= np.isfinite(col["L_pot"])
    if not ok.any():
        raise ValueError("No hay ningún periodo con Y, L y capital a la vez")
    b = len(ok) - int(np.argmax(ok[::-1]))
    a = b
    while a > 0 and ok[a - 1]:
        a -= 1
    if b - a < 8:
        raise ValueError("Menos de 8 periodos con Y, L y capital a la vez")
    sl = slice(a, b)
    r = production_function(Y[sl], col["L"][sl], _alpha(req, ds), lam,
                            K=col["K"][sl] if cap == "K" else None,
                            I=col["I"][sl] if cap == "I" else None,
                            delta=float(req.get("delta", 0.05)), per_year=per_year,
                            L_pot=col["L_pot"][sl] if "L_pot" in col else None)
    n = len(Y)
    for k in ("Y_P", "gap", "tfp", "tfp_trend", "K", "L_pot"):
        full = np.full(n, np.nan)
        full[sl] = r[k]
        r[k] = full
    r["range"] = [a, b]
    return r


def route_c(req: dict) -> dict:
    ds = dataset_from_request(req)
    if "Y" not in ds.columns:
        raise ValueError("La serie no tiene la columna Y (PIB real)")
    sl = _window(ds, req)
    Y, t = ds.columns["Y"][sl], ds.t[sl]
    if np.any(Y <= 0):
        raise ValueError("El PIB debe ser positivo")
    col = {k: v[sl] for k, v in ds.columns.items()}
    lam = float(req.get("hp_lambda") or filters.DEFAULT_LAMBDA[ds.frequency])
    breaks = [b for b in (req.get("breaks") if req.get("breaks") is not None else ds.breaks())]
    breaks = [parse_period(b)[0] if isinstance(b, str) else float(b) for b in breaks]
    methods = req.get("methods") or list(METHODS)
    bad = set(methods) - set(METHODS)
    if bad:
        raise KeyError(f"Métodos desconocidos: {sorted(bad)}")

    # D-34: periodos proyectados (Y_proyeccion = 1, p. ej. WEO): entran en los filtros para atenuar
    # el sesgo de final de muestra, pero el «último» Y^P (tabla, «Usar este Y^P») es el del último
    # periodo observado
    pc = col.get("Y_proyeccion")
    projected = (np.nan_to_num(pc, nan=0.0) == 1) if pc is not None else np.zeros(len(Y), bool)
    observed = np.flatnonzero(~projected)
    if not observed.size:
        raise ValueError("Todos los periodos son proyecciones: no hay datos observados")

    results, notices = {}, []
    for m in methods:
        try:
            if m == "hp":
                r = filters.hp_filter(Y, lam)
            elif m in ("linear", "loglinear"):
                r = filters.trend(Y, t, m, breaks, req.get("trend_breaks", "none"))
            elif m == "production":
                r = _production(Y, col, req, lam, ds.per_year, ds)
            else:
                infl = None
                use_ph = req.get("kalman_phillips")
                if use_ph is None:                       # por defecto, lo que diga el CSV
                    use_ph = ds.meta.get("kalman_phillips", "si").split()[0].lower() \
                        not in ("no", "false", "0")
                if "pi" in col and use_ph:
                    pe = col["pi_e"] if "pi_e" in col else np.r_[np.nan, col["pi"][:-1]]
                    infl = col["pi"] - pe
                from .kalman import kalman_potential   # statsmodels tarda ~4 s en importarse
                r = kalman_potential(Y, lam, infl)
                notices += [{**n, "method": m} for n in r.pop("notices")]
            r["label"] = METHOD_LABELS[m]
            ok = np.isfinite(r["Y_P"])
            fin = np.flatnonzero(ok & ~projected)          # último periodo observado con potencial
            if not fin.size:
                raise ValueError("Sin potencial en ningún periodo observado")
            r["last_period"] = ds.periods[sl][fin[-1]]
            r["Y_P_last"] = float(r["Y_P"][fin[-1]])
            r["gap_last"] = float(r["gap"][fin[-1]])
            r["to_params"] = {"Y_P": r["Y_P_last"] * ds.per_year}
            fp = np.flatnonzero(ok & projected)
            if fp.size:                                    # informativo: final de la proyección
                r["proj_last_period"] = ds.periods[sl][fp[-1]]
                r["Y_P_proj_last"] = float(r["Y_P"][fp[-1]])
            results[m] = r
        except (ValueError, KeyError, np.linalg.LinAlgError) as exc:
            results[m] = {"label": METHOD_LABELS[m], "error": str(exc)}

    flags = filters.break_flags(t, breaks)
    if flags.any():
        notices.append({"code": "break_bias", "severity": "warning", "ref": "D-14",
                        "value": int(flags.sum()),
                        "message": "Hay un cambio de régimen cambiario dentro del periodo: los "
                                   "filtros (HP, Kalman, tendencias sin ruptura) pueden sesgarse "
                                   "cerca de esa fecha. Las observaciones afectadas se marcan."})
    if not req.get("start") and ds.meta.get("inicio_sugerido"):
        notices.append({"code": "suggested_start", "severity": "info", "ref": "D-24",
                        "value": None,
                        "message": "Se usa el inicio sugerido por el conjunto de datos ("
                                   + ds.meta["inicio_sugerido"] + "). Puedes cambiarlo."})
    if projected.any():
        pp = [p for p, f in zip(ds.periods[sl], projected) if f]
        notices.append({"code": "projections", "severity": "warning", "ref": "D-34",
                        "value": len(pp),
                        "message": f"Los periodos {pp[0]}–{pp[-1]} son proyecciones (no datos "
                                   "observados) y se sombrean en los gráficos. Solo sirven para "
                                   "atenuar el sesgo de final de muestra de los filtros: la tabla "
                                   "y «Usar este Y^P» toman el último periodo observado ("
                                   f"{ds.periods[sl][observed[-1]]})."})
    end_n = 2 * ds.per_year
    notices.append({"code": "endpoint_bias", "severity": "info", "ref": "",
                    "value": end_n,
                    "message": f"Los últimos {end_n} periodos son menos fiables en el HP y en el "
                               "Kalman suavizado (problema de final de muestra): se revisarán "
                               "cuando haya datos nuevos."})
    if ds.synthetic:
        notices.insert(0, {"code": "synthetic_data", "severity": "warning", "ref": "",
                           "value": None,
                           "message": "DATOS SINTÉTICOS: la serie no es real; sirve solo para "
                                      "probar los métodos."})
    out = {
        "route": "C", "dataset": ds.describe(), "frequency": ds.frequency,
        "per_year": ds.per_year, "periods": ds.periods[sl], "t": t, "Y": Y,
        "hp_lambda": lam, "breaks": breaks, "break_flags": flags, "methods": results,
        "projected": projected, "last_observed": ds.periods[sl][observed[-1]],
        "notices": notices,
    }
    lambdas = req.get("lambdas") or ([6.25, 25, 100, 400, 1600] if ds.per_year == 1
                                     else [100, 400, 1600, 6400, 25600])
    out["hp_sensitivity"] = filters.hp_lambda_sensitivity(Y, [float(x) for x in lambdas])
    if ds.synthetic and "Y_P_true" in col:
        truth = {"Y_P": col["Y_P_true"], "gap": Y / col["Y_P_true"] - 1.0}
        out["truth"] = truth
        out["accuracy"] = {}
        for m, r in results.items():
            if "gap" in r:
                k = np.isfinite(r["gap"])
                e = r["gap"][k] - truth["gap"][k]
                out["accuracy"][m] = {"rmse_gap": float(np.sqrt(np.mean(e ** 2))),
                                      "corr_gap": float(np.corrcoef(r["gap"][k],
                                                                    truth["gap"][k])[0, 1])}
    ok = [r for r in results.values() if "gap" in r]
    if ok:
        last = [r["Y_P_last"] for r in ok]
        out["comparison"] = {"Y_P_last_min": min(last), "Y_P_last_max": max(last),
                             "gap_last_min": min(r["gap_last"] for r in ok),
                             "gap_last_max": max(r["gap_last"] for r in ok)}
    return out


# --------------------------------------------------------------------------- despacho

def run(req: dict) -> dict:
    route = req.get("route")
    if route == "datasets":
        return {"datasets": [load_dataset(d).describe() for d in list_datasets()]}
    if route == "A":
        res = route_a(req)
    elif route == "B":
        res = route_b(req)
    elif route == "C":
        res = route_c(req)
    else:
        raise ValueError(f"Vía desconocida: {route!r} (A, B, C o datasets)")
    return _clean(res)
