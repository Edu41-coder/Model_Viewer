"""API de los paquetes de país (D-31, etapa 13.5): run(request) → dict JSON.

La usa `engine.cli countries` (y, a través de él, web/api/countries.php). Acciones:

  {"action": "list"}                                   países guardados, presets y espacio usado
  {"action": "get", "iso3": "PER"}                     country.json, series y última validación
  {"action": "template"}                               plantilla CSV y columnas reconocidas
  {"action": "download", "iso3": "PER"}                descarga por ISO3 → borrador
  {"action": "upload", "iso3": "PER", "name": "Perú",
   "files": [{"name": "x.csv", "text": "…", "dataset": "trimestral"?, "flows": "sum"?}],
   "token": "…"?}                                      CSV subidos → borrador (nuevo o existente).
                                                       Un CSV mensual se agrega a trimestral
                                                       (D-33; flows: "sum" o "mean"); el resumen
                                                       va en "aggregated" y en extra.aggregations
  {"action": "upload_package", "zip_b64": "…"}         paquete exportado (zip) → borrador
  {"action": "update", "token": "…", "meta": {...},
   "headers": {"anual.csv": {"fuente": "…", "unidades": "…"}}}   valores del asistente
  {"action": "validate", "token": "…", "calibrate": true}         informe (con calibración de prueba)
  {"action": "save", "token": "…", "replace": false, "calibrate": true,
   "delete_current": "BOL"?}                           guarda; opcionalmente borra el país actual
  {"action": "discard", "token": "…"}
  {"action": "delete", "iso3": "BOL"}                  borrado real + sus descargas (D-31)
  {"action": "export", "iso3": "BOL"}                  zip del paquete (base64)
  {"action": "calibrate", "iso3": "PER"}               (re)genera calibration.json
  {"action": "calibrate", "iso3": "PER", "r_bar_source": "manual", "r_bar_manual": 0.02}
                                                       ídem cambiando la opción de r̄ (D-32)
  {"action": "rate_options", "iso3": "PER"}            opción de r̄ y tabla comparativa (D-32)
  {"action": "remove_calibration", "iso3": "PER"}
  {"action": "cache", "clear": false}                  espacio de la caché (y vaciarla)
  {"action": "import_inspect" | "import_preview" | "import_apply", …}
                                                       importador general de datos (D-35):
                                                       formato en engine/countries/import_data.py

Seguridad: los códigos, tokens y nombres se validan en engine/countries/registry.py; el
contenido de los CSV y del zip es dato no confiable (se valida antes de guardar, el zip solo
admite los nombres de un paquete y tamaños acotados, sin rutas).
"""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
import zipfile

import numpy as np

from engine.potential.data import parse_csv

from . import registry
from .calibrate import calibrate_files, calibrate_saved, calibration_text
from .monthly import MonthlyError, aggregate, is_monthly, summary_text
from .package import csv_frequency, sync_files
from .registry import CountryError
from .validate import KNOWN_COLUMNS, MAX_CSV_BYTES, validate_package

MAX_UPLOAD_FILES = 4
MAX_ZIP_BYTES = 8 * 1024 * 1024
HEADER_KEYS = ("titulo", "fuente", "fecha_descarga", "unidades", "notas")
EDITABLE_META = ("name", "currency", "base_year", "S_nominal", "regime", "breaks", "pi_star",
                 "start_suggested", "alpha_suggested", "kalman_phillips", "default_dataset",
                 "sources", "r_bar_source", "r_bar_manual")


# D-32: explicación de la opción por defecto de r̄ (asistente)
R_BAR_HINT = ("Automática: tasa de política (BIS) si hay al menos 8 años; si no, la pasiva; si "
              "no, la activa. Compara las opciones en la verificación (calibración de prueba)")


class ApiError(ValueError):
    """Error de la petición, explicable al usuario."""


# --------------------------------------------------------------------------- utilidades

def _dir_bytes(path) -> int:
    if not path.is_dir():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())


def _cache_root():
    from engine.tools.fetch_country import CACHE
    return CACHE


def _draft_response(token: str) -> dict:
    meta, files, extra = registry.read_staging(token)
    return {"token": token, "meta": meta, "extra": {k: v for k, v in extra.items()
                                                    if k != "validation"},
            "validation": extra.get("validation"),
            "exists": registry.ISO3.match(str(meta.get("iso3", ""))) is not None
            and registry.exists(meta["iso3"]),
            "files": {n: {"bytes": len(t.encode("utf-8")), "frequency": csv_frequency(t),
                          "header": _header_values(t)}
                      for n, t in files.items() if n.endswith(".csv")}}


def _header_values(text: str) -> dict:
    out = {}
    for ln in text.splitlines():
        if not ln.startswith("#"):
            break
        k, sep, v = ln[1:].partition(":")
        if sep and k.strip().lower() in HEADER_KEYS:
            out[k.strip().lower()] = v.strip()
    return out


def _store_validation(token: str, report: dict) -> None:
    meta, files, extra = registry.read_staging(token)
    d = registry.staging_dir(token)
    (d / "draft.json").write_text(json.dumps({"meta": meta, "extra": {**extra,
                                                                      "validation": report}},
                                             ensure_ascii=False, indent=1), encoding="utf-8")


def _check_text(text, label) -> str:
    if not isinstance(text, str):
        raise ApiError(f"{label}: el contenido debe ser texto")
    if len(text.encode("utf-8")) > MAX_CSV_BYTES:
        raise ApiError(f"{label}: el fichero supera {MAX_CSV_BYTES // 1048576} MiB")
    return text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")


def set_header(text: str, values: dict) -> str:
    """Pone (o sustituye) líneas '# clave: valor' de la cabecera de un CSV."""
    lines = text.splitlines()
    head = [ln for ln in lines if ln.startswith("#")]
    body = [ln for ln in lines if not ln.startswith("#")]
    for key, val in values.items():
        if key not in HEADER_KEYS + ("frecuencia", "sintetico"):
            raise ApiError(f"Clave de cabecera no permitida: {key!r}")
        val = re.sub(r"[\r\n]+", " ", str(val)).strip()[:600]
        idx = [i for i, ln in enumerate(head) if ln[1:].partition(":")[0].strip().lower() == key]
        if idx:
            head[idx[0]] = f"# {key}: {val}"
        elif val:
            head.append(f"# {key}: {val}")
    return "\n".join(head + body) + "\n"


# --------------------------------------------------------------------------- sugerencias (CSV)

def _suggest_from_files(iso3: str, name: str | None, files: dict[str, str]) -> tuple[dict, dict]:
    """country.json sugerido para CSV subidos (como fetch_country.build para las descargas)."""
    from engine.tools.fetch_country import COUNTRIES_ES, euro_suggestions, suggested_start
    es_name, code, symbol = COUNTRIES_ES.get(iso3, (None, "", ""))
    names = sorted(n.rsplit(".", 1)[0] for n in files if n.endswith(".csv"))
    default = "anual" if "anual" in names else names[0]
    meta = {"schema_version": registry.SCHEMA_VERSION, "iso3": iso3,
            "name": (name or es_name or iso3).strip()[:80],
            "currency": {"code": code, "symbol": symbol,
                         "units": f"millones de {symbol or 'moneda local'}"},
            "S_nominal": 1.0, "regime": {"current": "flexible"}, "breaks": {},
            "kalman_phillips": True, "default_dataset": default, "r_bar_source": "auto",
            "sources": "", "created": registry.today(), "origin": "csv"}
    sug = {"name": "Nombre que escribiste" if name else "Sin nombre: escríbelo",
           "S_nominal": "Sin columna S: escribe el tipo de cambio (moneda local por USD)",
           "regime": "Compruébalo: los datos no informan del régimen cambiario",
           "kalman_phillips": "Por defecto, sí (paper)",
           "r_bar_source": R_BAR_HINT}
    spans = {}
    for n in names:
        try:
            ds = parse_csv(files[f"{n}.csv"], n)
        except ValueError:
            continue                                 # el validador lo explicará
        meta["breaks"].setdefault(ds.frequency, [])
        spans[ds.frequency] = (float(ds.t[0]), float(ds.t[-1]))
        col = ds.columns
        if ds.frequency != "anual":
            continue
        if "S" in col and np.isfinite(col["S"]).any():
            k = int(np.flatnonzero(np.isfinite(col["S"]))[-1])
            meta["S_nominal"] = round(float(col["S"][k]), 4)
            sug["S_nominal"] = f"Último dato de la columna S ({ds.periods[k]})"
        if "pi" in col:
            pi = {int(p): 100 * float(v) for p, v in zip(ds.periods, col["pi"]) if np.isfinite(v)}
            y0 = int(ds.periods[int(np.argmax(np.isfinite(col["Y"])))])
            start, txt = suggested_start(pi, y0)
            meta["start_suggested"] = str(start)
            sug["start_suggested"] = txt
        if "labsh_pwt" in col and np.isfinite(col["labsh_pwt"]).any():
            yrs = np.array([int(p) for p in ds.periods])
            sel = np.isfinite(col["labsh_pwt"]) & (yrs >= 1990)
            if sel.any():
                meta["alpha_suggested"] = round(1 - float(np.mean(col["labsh_pwt"][sel])), 3)
                sug["alpha_suggested"] = "1 − participación media del trabajo (labsh_pwt, desde 1990)"
        fuente = ds.meta.get("fuente")
        if fuente and not meta["sources"]:
            meta["sources"] = fuente[:300]
    euro = euro_suggestions(iso3, spans)                # D-33 (b)
    if euro:
        meta["regime"] = euro[0]
        for f, b in euro[1].items():
            meta["breaks"][f] = b
        sug.update(euro[2])
    if "alpha_suggested" not in meta:
        sug["alpha_suggested"] = "Sin participación del trabajo: se usará 0,3 (paper)"
    sug["pi_star"] = "Sin dato: escribe la meta de inflación (o la inflación de medio plazo)"
    return meta, sug


def _dataset_name(text: str, wanted: str | None, taken: set) -> str:
    if wanted:
        return registry.check_dataset_name(wanted)
    freq = csv_frequency(text) or "anual"
    base = freq
    try:
        ds = parse_csv(text)
        if "Y_proyeccion" in ds.columns and np.any(ds.columns["Y_proyeccion"] == 1):
            base = "anual_con_proyecciones"
    except ValueError:
        pass
    name, k = base, 2
    while name in taken:
        name, k = f"{base}_{k}", k + 1
    return name


# --------------------------------------------------------------------------- acciones

def act_list(req):
    from engine.model.params import preset_ids
    countries = registry.list_countries()
    presets = set(preset_ids())
    for c in countries:
        pid = None
        if c["has_calibration"]:
            try:
                pid = json.loads((registry.country_dir(c["iso3"]) / "calibration.json")
                                 .read_text(encoding="utf-8")).get("id")
            except (ValueError, OSError):
                pid = None
        c["preset_id"] = pid if pid in presets else None
    return {"countries": countries,
            "storage_bytes": sum(c["bytes"] for c in countries),
            "cache_bytes": _dir_bytes(_cache_root())}


def act_get(req):
    iso3 = registry.check_iso3(req.get("iso3"))
    meta = registry.read_country(iso3)
    d = registry.country_dir(iso3)
    val = None
    if (d / "validation.json").is_file():
        val = json.loads((d / "validation.json").read_text(encoding="utf-8"))
    return {"meta": meta, "datasets": registry.dataset_names(iso3), "validation": val,
            "bytes": registry.package_bytes(iso3),
            "has_calibration": (d / "calibration.json").is_file()}


def act_template(req):
    text = ("# titulo: <País> — datos anuales para el PIB potencial\n"
            "# fuente: <institución, cuadro y enlace>\n"
            "# fecha_descarga: AAAA-MM-DD\n"
            "# frecuencia: anual\n"
            "# sintetico: no\n"
            "# unidades: Y, I, K en millones de <moneda> de <año base>; L en miles; pi, i en fracción "
            "(0.05 = 5 %); S en moneda local por USD\n"
            "periodo,Y,pi,i,S,I,L\n"
            "2000,100000,0.035,0.08,3.5,20000,12000\n"
            "2001,103000,0.030,0.075,3.6,21000,12200\n")
    return {"csv": text, "columns": KNOWN_COLUMNS,
            "rules": ["Separador: coma. Decimales: punto. Celdas vacías si falta un dato.",
                      "Primera columna 'periodo': 1995 (anual), 1995Q1 (trimestral) o 1995-01 / "
                      "1995M01 (mensual), consecutivos y en orden.",
                      "Una serie mensual se convierte en trimestral al subirla (D-33): los flujos "
                      "se suman (o se promedian, si son índices), las tasas se promedian y K "
                      "toma el último mes; solo cuentan los trimestres completos.",
                      "Y (PIB real) es obligatoria y positiva; las tasas van en fracción.",
                      "Un fichero por frecuencia (anual y, si la hay, trimestral o mensual)."]}


def act_download(req):
    from engine.tools.fetch_country import FetchError, import_country
    iso3 = registry.check_iso3(str(req.get("iso3", "")).strip().upper())
    try:
        r = import_country(iso3, force=bool(req.get("force")))
    except FetchError as exc:
        raise ApiError(str(exc)) from None
    return _draft_response(r["token"])


def act_upload(req):
    items = req.get("files")
    if not isinstance(items, list) or not items:
        raise ApiError("No hay ficheros")
    if len(items) > MAX_UPLOAD_FILES:
        raise ApiError(f"Como máximo {MAX_UPLOAD_FILES} ficheros a la vez")
    token = req.get("token")
    if token:
        meta, files, extra = registry.read_staging(token)
    else:
        iso3 = registry.check_iso3(str(req.get("iso3", "")).strip().upper())
        meta, files, extra = None, {}, {}
    added, aggregated = {}, {}
    aggs = dict(extra.get("aggregations") or {})
    for it in items:
        if not isinstance(it, dict):
            raise ApiError("Formato de fichero no válido")
        label = str(it.get("name", "fichero"))[:80]
        text = _check_text(it.get("text"), label)
        agg = None
        if is_monthly(text):                         # D-33 (a): mensual → trimestral
            flows = it.get("flows") or "sum"
            try:
                text, summ = aggregate(text, flows)
            except MonthlyError as exc:
                raise ApiError(f"{label}: {exc}") from None
            agg = {"source": label, "flows": flows, "summary": summ, "text": summary_text(summ)}
        name = _dataset_name(text, it.get("dataset"), set(n.rsplit(".", 1)[0] for n in files))
        files[f"{name}.csv"] = text
        added[label] = f"{name}.csv"
        if agg:
            aggs[f"{name}.csv"] = aggregated[label] = agg
        else:
            aggs.pop(f"{name}.csv", None)            # sustituida por una serie no mensual
    if token:
        meta.setdefault("breaks", {})
        for n, t in files.items():
            f = csv_frequency(t) if n.endswith(".csv") else None
            if f:
                meta["breaks"].setdefault(f, [])
        registry.update_staging(token, meta=meta, files={v: files[v] for v in added.values()},
                                extra={**extra, "aggregations": aggs})
    else:
        meta, sug = _suggest_from_files(iso3, req.get("name"), files)
        token = registry.create_staging(meta, files, {"suggestions": sug, "missing": [],
                                                      "aggregations": aggs})
    meta, files, _ = registry.read_staging(token)
    _store_validation(token, validate_package(meta, sync_files(meta, files)))
    return {**_draft_response(token), "added": added, "aggregated": aggregated}


def act_upload_package(req):
    raw = req.get("zip_b64")
    if not isinstance(raw, str):
        raise ApiError("Falta el zip")
    try:
        data = base64.b64decode(raw, validate=True)
    except ValueError:
        raise ApiError("El zip no está bien codificado") from None
    if len(data) > MAX_ZIP_BYTES:
        raise ApiError("El zip es demasiado grande")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ApiError("El fichero no es un zip válido") from None
    files, meta = {}, None
    total = 0
    for info in zf.infolist():
        name = info.filename
        if info.is_dir():
            continue
        stem, dot, ext = name.rpartition(".")
        ok = name in registry.JSON_FILES or (ext == "csv" and registry.DATASET_NAME.match(stem))
        if not ok or "/" in name or "\\" in name:
            raise ApiError(f"El zip contiene un fichero no permitido: {name!r}")
        total += info.file_size
        if info.file_size > MAX_CSV_BYTES or total > MAX_ZIP_BYTES:
            raise ApiError("El zip contiene ficheros demasiado grandes")
        text = zf.read(info).decode("utf-8")
        if name == "country.json":
            meta = json.loads(text)
        elif name != "validation.json":
            files[name] = text
    if not isinstance(meta, dict):
        raise ApiError("El zip no contiene country.json")
    registry.check_iso3(meta.get("iso3"))
    token = registry.create_staging(meta, files, {"suggestions": {}, "missing": [],
                                                  "from_package": True})
    _store_validation(token, validate_package(meta, sync_files(meta, files)))
    return _draft_response(token)


def act_update(req):
    token = req.get("token")
    meta, files, _ = registry.read_staging(token)
    new = req.get("meta") or {}
    if not isinstance(new, dict):
        raise ApiError("'meta' debe ser un objeto")
    for k, v in new.items():
        if k not in EDITABLE_META:
            raise ApiError(f"Campo no editable: {k!r}")
        if v is None:
            meta.pop(k, None)                         # p. ej. r_bar_manual al dejar «manual»
        else:
            meta[k] = v
    changed = {}
    for fname, vals in (req.get("headers") or {}).items():
        if fname not in files or not isinstance(vals, dict):
            raise ApiError(f"Fichero desconocido: {fname!r}")
        changed[fname] = set_header(files[fname], vals)
    registry.update_staging(token, meta=meta, files=changed)
    meta, files, _ = registry.read_staging(token)
    _store_validation(token, validate_package(meta, sync_files(meta, files)))
    return _draft_response(token)


def act_validate(req):
    token = req.get("token")
    meta, files, _ = registry.read_staging(token)
    files = sync_files(meta, files)
    preset, cal_error = None, None
    if req.get("calibrate"):
        try:
            preset, _ = calibrate_files(meta, files)
        except (ValueError, KeyError) as exc:
            cal_error = str(exc)
    rep = validate_package(meta, files, preset=preset)
    if cal_error:
        rep["items"].append({"level": "warning", "stage": "modelo", "code": "calibration_failed",
                             "message": f"No se puede calibrar el país: {cal_error}",
                             "hint": "Puedes guardarlo sin calibración: sus datos servirán "
                                     "para la sección 5."})
        rep["counts"]["warning"] += 1
    _store_validation(token, rep)
    out = _draft_response(token)
    if preset is not None:
        out["calibration"] = _preset_summary(preset)
    return out


def _preset_summary(preset: dict) -> dict:
    P = preset["params"]
    est = preset.get("estimation") or {}
    return {"id": preset["id"], "label": preset["label"], "mode": preset["mode"],
            "warnings": est.get("warnings", []),
            # D-32: r̄ elegido y comparación de las opciones (si el informe la trae)
            "r_bar": {"value": P["r_bar"]["value"], "status": P["r_bar"]["status"],
                      "source": P["r_bar"]["source"], **(est.get("r_bar_source") or {}),
                      "options": est.get("r_bar_options"),
                      "psi_data": P["psi"]["value"],
                      "psi_ss": est.get("steady_state_psi")},
            "estimated": sorted(k for k, e in P.items() if e["status"] == "estimated"),
            "paper": sorted(k for k, e in P.items() if e["status"] in ("paper", "macronia")),
            "Y_P": P["Y_P"]["value"]}


def act_save(req):
    token = req.get("token")
    meta, files, _ = registry.read_staging(token)
    iso3 = registry.check_iso3(meta.get("iso3"))
    files = sync_files(meta, files)
    rep = validate_package(meta, files)
    if not rep["ok"]:
        _store_validation(token, rep)
        raise ApiError("No se puede guardar: el informe tiene errores. Corrígelos y vuelve a "
                       "validar.")
    delete_current = req.get("delete_current")
    if delete_current is not None:
        registry.check_iso3(delete_current)
    if registry.exists(iso3) and not req.get("replace"):
        raise ApiError(f"Ya hay datos guardados de {meta.get('name', iso3)}: confirma que "
                       "quieres sustituirlos")
    registry.update_staging(token, files=files)
    registry.commit_staging(token, replace=bool(req.get("replace")))
    out = {"iso3": iso3, "calibration": None, "deleted": None}
    if req.get("calibrate"):
        try:
            preset = calibrate_saved(iso3)
            out["calibration"] = _preset_summary(preset)
            rep = validate_package(meta, files, preset=preset)
        except (ValueError, KeyError) as exc:
            out["calibration_error"] = str(exc)
    d = registry.country_dir(iso3)
    (d / "validation.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8")
    out["validation"] = rep
    if delete_current and delete_current != iso3 and registry.exists(delete_current):
        out["deleted"] = act_delete({"iso3": delete_current})
    out["list"] = act_list({})
    return out


def act_discard(req):
    registry.discard_staging(req.get("token"))
    return {"discarded": True}


def act_delete(req):
    from engine.tools.fetch_country import purge_raw
    iso3 = registry.check_iso3(req.get("iso3"))
    freed = registry.delete_country(iso3)
    freed += purge_raw(iso3)
    return {"iso3": iso3, "freed_bytes": freed, "list": act_list({})}


def act_export(req):
    iso3 = registry.check_iso3(req.get("iso3"))
    d = registry.country_dir(iso3)
    if not registry.exists(iso3):
        raise ApiError(f"No hay datos guardados de {iso3}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(d.iterdir()):
            if f.is_file() and not f.is_symlink():
                zf.write(f, f.name)
    data = buf.getvalue()
    name = registry.read_country(iso3).get("name", iso3)
    return {"filename": f"pais_{iso3}_{registry.today()}.zip", "name": name,
            "bytes": len(data), "zip_b64": base64.b64encode(data).decode("ascii")}


def act_calibrate(req):
    iso3 = registry.check_iso3(req.get("iso3"))
    if not registry.exists(iso3):
        raise ApiError(f"No hay datos guardados de {iso3}")
    # D-32: «(Re)calibrar» puede cambiar la opción de r̄ (se guarda en country.json)
    changes = {k: req[k] for k in ("r_bar_source", "r_bar_manual") if k in req}
    if changes:
        if changes.get("r_bar_source") != "manual" and "r_bar_source" in changes:
            changes.setdefault("r_bar_manual", None)
        if iso3 == "BOL" and changes.get("r_bar_source") == "lending":
            changes["r_bar_source"] = None        # Bolivia: la activa es su valor sin campo (D-25)
        registry.update_country_meta(iso3, changes)
    preset = calibrate_saved(iso3)
    meta = registry.read_country(iso3)
    d = registry.country_dir(iso3)
    files = {f.name: f.read_text(encoding="utf-8") for f in d.glob("*.csv")}
    rep = validate_package(meta, files, preset=preset)
    (d / "validation.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8")
    return {"calibration": _preset_summary(preset), "validation": rep}


def act_rate_options(req):
    """D-32: opción de r̄ de un país guardado y la tabla comparativa (para «(Re)calibrar»). Usa
    su calibración si la tiene; si no, calibra sin escribir nada (≈ 7 s)."""
    from engine.countries.calibrate import calibration_dataset, options_from_preset
    iso3 = registry.check_iso3(req.get("iso3"))
    if not registry.exists(iso3):
        raise ApiError(f"No hay datos guardados de {iso3}")
    meta = registry.read_country(iso3)
    d = registry.country_dir(iso3)
    p = d / "calibration.json"
    preset = (json.loads(p.read_text(encoding="utf-8")) if p.is_file()
              else calibrate_saved(iso3, write=False))
    rb = _preset_summary(preset)["r_bar"]
    if not rb.get("options"):
        files = {f.name: f.read_text(encoding="utf-8") for f in d.glob("*.csv")}
        rb["options"] = options_from_preset(preset, calibration_dataset(meta, files))
        src = meta.get("r_bar_source") or "lending"
        rb.setdefault("requested", src)
        rb.setdefault("used", src if rb["status"] == "data" else None)
    return {"iso3": iso3, "name": meta.get("name", iso3), "r_bar": rb,
            "current": meta.get("r_bar_source") or "lending",
            "manual": meta.get("r_bar_manual"), "has_calibration": p.is_file()}


def act_remove_calibration(req):
    iso3 = registry.check_iso3(req.get("iso3"))
    return {"removed": registry.delete_calibration(iso3)}


def act_cache(req):
    root = _cache_root()
    before = _dir_bytes(root)
    if req.get("clear"):
        for sub in ("raw", "pwt"):
            p = root / sub
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
    return {"bytes_before": before, "bytes": _dir_bytes(root)}


ACTIONS = {"list": act_list, "get": act_get, "template": act_template, "download": act_download,
           "upload": act_upload, "upload_package": act_upload_package, "update": act_update,
           "validate": act_validate, "save": act_save, "discard": act_discard,
           "delete": act_delete, "export": act_export, "calibrate": act_calibrate,
           "rate_options": act_rate_options,
           "remove_calibration": act_remove_calibration, "cache": act_cache}


def _import_action(name):
    """Acciones del importador general (D-35, 16.4): sus errores explicables pasan a ApiError."""
    def fn(req):
        from . import import_data
        try:
            out = getattr(import_data, f"act_{name}")(req)
        except import_data.ImportError_ as exc:
            raise ApiError(str(exc)) from None
        if name == "import_apply":
            _store_validation(out["token"], out["validation"])
            if req.get("token"):                     # desde el asistente: borrador actualizado
                out["draft"] = _draft_response(out["token"])
        return out
    return fn


for _n in ("import_inspect", "import_preview", "import_apply"):
    ACTIONS[_n] = _import_action(_n)


def run(req: dict) -> dict:
    if not isinstance(req, dict):
        raise ApiError("La petición debe ser un objeto JSON")
    fn = ACTIONS.get(req.get("action"))
    if fn is None:
        raise ApiError(f"Acción desconocida: {req.get('action')!r}")
    return fn(req)
