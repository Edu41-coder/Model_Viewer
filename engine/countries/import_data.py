"""Acciones de la API del importador general de datos (D-35, etapa 16.4).

Sin estado: el navegador conserva el fichero y lo envía (base64) en cada paso; el servidor lo lee
en memoria y nunca lo escribe en disco (solo se guarda el CSV resultante, en un borrador).

  {"action": "import_inspect", "file_b64": "…", "filename": "x.xlsx", "sheet": "…"?}
      → hojas, resumen de la tabla, periodos y propuesta de correspondencia
  {"action": "import_preview", …inspect, "mapping": [{index, target, scale, transform}],
   "flows": "sum", "header": {"fuente": "…", "unidades": "…"},
   "iso3": "BOL" | "token": "…", "dataset": "trimestral", "new_series": false}
      → CSV construido (resumen) y vista previa de la fusión con la serie elegida
  {"action": "import_apply", …preview, "modes": {"Y": "fill", …}}
      → borrador con la serie fusionada y su verificación (para un país guardado se crea un
        borrador a partir del paquete; se guarda con la acción "save" y "replace": true)
"""
from __future__ import annotations

import base64
import binascii

from . import registry
from .mapping import TRANSFORM_LABEL, MappingError, build_csv, propose
from .merge import MODES, MergeError, merge, preview
from .package import csv_frequency, sync_files
from .periods import PeriodError, interpret
from .tabular import MAX_BYTES, TableError, read_table
from .validate import KNOWN_COLUMNS, validate_package


class ImportError_(ValueError):
    """Error explicable de la petición (lo convierte en ApiError api.run)."""


def _file(req) -> tuple[bytes, str]:
    raw = req.get("file_b64")
    name = str(req.get("filename") or "fichero")[:120]
    if not isinstance(raw, str) or not raw:
        raise ImportError_("Falta el fichero")
    if len(raw) > (MAX_BYTES * 4) // 3 + 8:
        raise ImportError_(f"El fichero supera {MAX_BYTES // 1048576} MiB")
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        raise ImportError_("El fichero no está bien codificado") from None
    return data, name


def _table(req):
    data, name = _file(req)
    sheet = req.get("sheet") or None
    if sheet is not None and not isinstance(sheet, str):
        raise ImportError_("Hoja no válida")
    try:
        return read_table(data, name, sheet), name
    except TableError as exc:
        raise ImportError_(str(exc)) from None


def act_import_inspect(req):
    t, name = _table(req)
    out = {"filename": name, "table": t.summary(),
           "targets": {k: v for k, v in KNOWN_COLUMNS.items() if k != "Y_proyeccion"},
           "transforms": {k or "": v for k, v in TRANSFORM_LABEL.items()},
           "modes": MODES}
    try:
        pr = interpret(t.labels)
    except PeriodError as exc:
        out["period_error"] = str(exc)
        return out
    out["proposal"] = propose(t, pr)
    return out


def _target(req) -> tuple[dict, dict[str, str], str | None, dict | None]:
    """(meta, ficheros, token o None, extra) del país guardado o del borrador."""
    token = req.get("token")
    if token:
        meta, files, extra = registry.read_staging(token)
        return meta, files, token, extra
    iso3 = registry.check_iso3(str(req.get("iso3", "")).strip().upper())
    if not registry.exists(iso3):
        raise ImportError_(f"No hay ningún país guardado con el código {iso3}")
    d = registry.country_dir(iso3)
    meta = registry.read_country(iso3)
    files = {f.name: f.read_text(encoding="utf-8") for f in sorted(d.glob("*.csv"))}
    if (d / "calibration.json").is_file():
        files["calibration.json"] = (d / "calibration.json").read_text(encoding="utf-8")
    return meta, files, None, None


def _built(req, t, name):
    mapping = req.get("mapping")
    flows = req.get("flows") or "sum"
    if flows not in ("sum", "mean"):
        raise ImportError_("Regla de agregación no válida")
    header = req.get("header") or {}
    if not isinstance(header, dict):
        raise ImportError_("Cabecera no válida")
    header = {k: str(header.get(k) or "").strip()[:600] for k in ("fuente", "unidades")}
    if not header["fuente"]:
        raise ImportError_("Escribe la fuente de los datos (institución y cuadro)")
    label = f"{name}" + (f", hoja {t.sheet}" if t.sheet else "")
    try:
        text, rep = build_csv(t, mapping, flows=flows, source_label=label, header=header)
    except (MappingError, PeriodError) as exc:
        raise ImportError_(str(exc)) from None
    return text, rep, header


def _dataset(req, files: dict, freq: str) -> tuple[str, bool]:
    """Nombre de la serie destino y si es nueva."""
    name = req.get("dataset")
    new = bool(req.get("new_series"))
    if not isinstance(name, str) or not name:
        same = [n[:-4] for n, tx in files.items() if n.endswith(".csv") and csv_frequency(tx) == freq
                and "proyecciones" not in n]
        if same and not new:
            return same[0], False
        name = freq
        k = 2
        while f"{name}.csv" in files:
            name, k = f"{freq}_{k}", k + 1
        return name, True
    try:
        name = registry.check_dataset_name(name)
    except registry.CountryError as exc:
        raise ImportError_(str(exc)) from None
    exists = f"{name}.csv" in files
    if new and exists:
        raise ImportError_(f"Ya hay una serie «{name}»: elige otro nombre")
    if not new and not exists:
        raise ImportError_(f"No existe la serie «{name}»")
    if exists and csv_frequency(files[f"{name}.csv"]) != freq:
        raise ImportError_(f"La serie «{name}» es {csv_frequency(files[f'{name}.csv'])} y lo "
                           f"importado, {freq}: elige otra o una serie nueva")
    return name, new


def _datasets(files: dict) -> list[dict]:
    return [{"name": n[:-4], "frequency": csv_frequency(tx)} for n, tx in sorted(files.items())
            if n.endswith(".csv")]


def act_import_preview(req):
    t, name = _table(req)
    meta, files, token, _ = _target(req)
    text, rep, _ = _built(req, t, name)
    ds, new = _dataset(req, files, rep["frequency"])
    try:
        pv = preview(None if new else files[f"{ds}.csv"], text)
    except MergeError as exc:
        raise ImportError_(str(exc)) from None
    return {"build": rep, "dataset": ds, "new_series": new, "preview": pv,
            "datasets": _datasets(files), "csv_head": "\n".join(text.splitlines()[:14])}


def act_import_apply(req):
    t, name = _table(req)
    meta, files, token, extra = _target(req)
    text, rep, header = _built(req, t, name)
    ds, new = _dataset(req, files, rep["frequency"])
    modes = req.get("modes") or {}
    if not isinstance(modes, dict):
        raise ImportError_("Modos no válidos")
    try:
        merged, mrep = merge(None if new else files[f"{ds}.csv"], text, modes,
                             date=registry.today(), note=header["fuente"])
    except MergeError as exc:
        raise ImportError_(str(exc)) from None
    fname = f"{ds}.csv"
    if token is None:
        # país guardado: borrador a partir del paquete (se guarda con save + replace)
        files[fname] = merged
        token = registry.create_staging(meta, files, {"suggestions": {}, "missing": [],
                                                      "import": {"dataset": ds, "report": mrep,
                                                                 "from_saved": True}})
    else:
        meta.setdefault("breaks", {}).setdefault(rep["frequency"], [])
        registry.update_staging(token, meta=meta, files={fname: merged},
                                extra={**(extra or {}), "import": {"dataset": ds, "report": mrep}})
    meta, files, _ = registry.read_staging(token)
    vrep = validate_package(meta, sync_files(meta, files))
    return {"token": token, "dataset": ds, "new_series": new, "merge": mrep, "validation": vrep,
            "iso3": meta.get("iso3"), "name": meta.get("name")}
