"""Registro de paquetes de país (D-31).

Cada país es una carpeta ``storage/countries/<ISO3>/``:

    country.json        metadatos y valores del modelo (esquema más abajo)
    <nombre>.csv        series en el formato de engine/potential/data.py
                        (anual.csv, anual_con_proyecciones.csv, trimestral.csv, …)
    calibration.json    preset para las secciones 1–4 (opcional, etapa 13.4)
    validation.json     último informe de verificación (etapa 13.2)

Seguridad: los códigos ISO3 y los nombres de fichero se validan con expresiones regulares y
las rutas se comprueban dentro de la raíz; nunca se aceptan rutas del usuario. Solo Python
escribe aquí, y cada escritura de un paquete es atómica (carpeta temporal + rename).

La raíz es ``storage/countries`` salvo que la variable de entorno ``MV_COUNTRIES_DIR`` indique
otra: los tests la apuntan a una copia de la versión congelada de ``tests/fixtures/countries``,
de modo que borrar un país en la interfaz no rompe ninguna prueba.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = ROOT / "storage" / "countries"
SCHEMA_VERSION = 1

ISO3 = re.compile(r"^[A-Z]{3}$")
DATASET_NAME = re.compile(r"^[a-z0-9_]{1,40}$")
JSON_FILES = ("country.json", "calibration.json", "validation.json")
MAX_FILE_BYTES = 8 * 1024 * 1024

# Campos de country.json: (tipo, obligatorio). Los valores del modelo los pide el asistente
# de importación (etapa 13.6) cuando los datos no los traen.
COUNTRY_FIELDS = {
    "schema_version": (int, True),
    "iso3": (str, True),
    "name": (str, True),
    "currency": (dict, True),          # {"code": "BOB", "symbol": "Bs", "units": "millones de Bs de 2017"}
    "base_year": (int, False),
    "S_nominal": (float, True),        # moneda nacional por USD (solo para convertir niveles)
    "regime": (dict, True),            # {"current": "flexible"|"fixed", "since": "AAAA-MM-DD", "note": …}
    "breaks": (dict, False),           # {"anual": ["2012", …], "trimestral": ["2011Q4", …]}
    "pi_star": (float, False),
    "start_suggested": (str, False),
    "alpha_suggested": (float, False),
    "kalman_phillips": (bool, False),
    "r_bar_source": (str, False),      # D-32: auto|policy|deposit|lending|implied|manual (sin campo = lending)
    "r_bar_manual": (float, False),    # D-32: r̄ en fracción si r_bar_source = manual
    "default_dataset": (str, True),
    "sources": (str, False),
    "downloaded": (str, False),
    "created": (str, False),
    "origin": (str, False),            # "download" | "csv" | "migrated"
}


# D-32: de dónde sale r̄ en la calibración del país
R_BAR_SOURCES = ("auto", "policy", "deposit", "lending", "implied", "manual")


class CountryError(ValueError):
    """Error de uso del registro (código o nombre no válido, país inexistente, …)."""


def countries_root() -> Path:
    env = os.environ.get("MV_COUNTRIES_DIR")
    return Path(env).resolve() if env else DEFAULT_ROOT


def check_iso3(iso3) -> str:
    if not isinstance(iso3, str) or not ISO3.match(iso3):
        raise CountryError(f"Código de país no válido: {iso3!r} (tres letras mayúsculas, ISO 3166-1 alfa-3)")
    return iso3


def check_dataset_name(name) -> str:
    if not isinstance(name, str) or not DATASET_NAME.match(name):
        raise CountryError(f"Nombre de serie no válido: {name!r} (minúsculas, cifras y '_')")
    return name


def _inside(path: Path, root: Path) -> Path:
    """Garantiza que la ruta (sin enlaces simbólicos) está dentro de la raíz."""
    if path.is_symlink():
        raise CountryError(f"Ruta no permitida: {path.name}")
    if root not in path.resolve().parents:
        raise CountryError(f"Ruta fuera del registro: {path.name}")
    return path


def country_dir(iso3: str, root: Path | None = None) -> Path:
    root = root or countries_root()
    return _inside(root / check_iso3(iso3), root)


def exists(iso3: str, root: Path | None = None) -> bool:
    d = country_dir(iso3, root)
    return d.is_dir() and (d / "country.json").is_file()


def read_country(iso3: str, root: Path | None = None) -> dict:
    d = country_dir(iso3, root)
    if not (d / "country.json").is_file():
        raise CountryError(f"No hay datos guardados para {iso3}")
    return json.loads((d / "country.json").read_text(encoding="utf-8"))


def dataset_names(iso3: str, root: Path | None = None) -> list[str]:
    d = country_dir(iso3, root)
    return sorted(f.stem for f in d.glob("*.csv") if DATASET_NAME.match(f.stem)
                  and not f.is_symlink())


def dataset_path(iso3: str, name: str, root: Path | None = None) -> Path:
    d = country_dir(iso3, root)
    p = d / f"{check_dataset_name(name)}.csv"
    if not p.is_file():
        raise CountryError(f"{iso3} no tiene la serie {name!r}")
    return _inside(p, root or countries_root())


def package_bytes(iso3: str, root: Path | None = None) -> int:
    d = country_dir(iso3, root)
    return sum(f.stat().st_size for f in d.iterdir() if f.is_file() and not f.is_symlink())


def list_countries(root: Path | None = None) -> list[dict]:
    """Resumen de los países guardados, en orden alfabético de nombre."""
    root = root or countries_root()
    if not root.is_dir():
        return []
    out = []
    for d in root.iterdir():
        if not (d.is_dir() and ISO3.match(d.name) and not d.is_symlink()
                and (d / "country.json").is_file()):
            continue
        try:
            meta = read_country(d.name, root)
        except (ValueError, OSError):
            continue                                    # paquete dañado: no se lista
        out.append({"iso3": d.name, "name": meta.get("name", d.name),
                    "datasets": dataset_names(d.name, root),
                    "default_dataset": meta.get("default_dataset"),
                    "has_calibration": (d / "calibration.json").is_file(),
                    "has_validation": (d / "validation.json").is_file(),
                    "bytes": package_bytes(d.name, root),
                    "downloaded": meta.get("downloaded"), "origin": meta.get("origin")})
    return sorted(out, key=lambda c: c["name"].lower())


def check_country_meta(meta: dict) -> list[str]:
    """Errores de esquema de country.json (lista vacía si es correcto)."""
    errs = []
    if not isinstance(meta, dict):
        return ["country.json debe ser un objeto"]
    for k, (typ, required) in COUNTRY_FIELDS.items():
        if k not in meta or meta[k] is None:
            if required:
                errs.append(f"Falta el campo obligatorio '{k}'")
            continue
        v = meta[k]
        ok = (isinstance(v, (int, float)) and not isinstance(v, bool)) if typ is float \
            else (isinstance(v, int) and not isinstance(v, bool)) if typ is int \
            else isinstance(v, typ)
        if not ok:
            errs.append(f"El campo '{k}' debe ser de tipo {typ.__name__}")
    src = meta.get("r_bar_source")
    if src is not None and src not in R_BAR_SOURCES:
        errs.append(f"'r_bar_source' debe ser uno de: {', '.join(R_BAR_SOURCES)}")
    if src == "manual" and not isinstance(meta.get("r_bar_manual"), (int, float)):
        errs.append("Con r_bar_source = manual hace falta 'r_bar_manual' (fracción, p. ej. 0.02)")
    rm = meta.get("r_bar_manual")
    if isinstance(rm, (int, float)) and not isinstance(rm, bool) and not -0.05 <= rm <= 0.20:
        errs.append("'r_bar_manual' debe estar entre −0,05 y 0,20 (fracción: 0,02 = 2 %)")
    unknown = sorted(set(meta) - set(COUNTRY_FIELDS))
    if unknown:
        errs.append("Campos desconocidos: " + ", ".join(unknown))
    if errs:
        return errs
    if meta["schema_version"] != SCHEMA_VERSION:
        errs.append(f"Versión de esquema no soportada: {meta['schema_version']}")
    if not ISO3.match(meta["iso3"]):
        errs.append("'iso3' no es un código de tres letras mayúsculas")
    if not meta["name"].strip() or len(meta["name"]) > 80:
        errs.append("'name' debe tener entre 1 y 80 caracteres")
    if not (meta["S_nominal"] > 0):
        errs.append("'S_nominal' debe ser positivo")
    if meta["regime"].get("current") not in ("flexible", "fixed"):
        errs.append("'regime.current' debe ser 'flexible' o 'fixed'")
    if not DATASET_NAME.match(meta["default_dataset"]):
        errs.append("'default_dataset' no es un nombre de serie válido")
    return errs


def write_country(iso3: str, meta: dict, files: dict[str, str], *, replace: bool = False,
                  root: Path | None = None) -> Path:
    """Escribe un paquete completo de forma atómica.

    ``files``: {"anual.csv": texto, "calibration.json": texto, …}; ``meta`` es country.json.
    Con ``replace`` sustituye el paquete existente; si no, falla cuando ya existe.
    """
    root = root or countries_root()
    check_iso3(iso3)
    errs = check_country_meta(meta)
    if errs:
        raise CountryError("country.json no válido: " + "; ".join(errs))
    if meta["iso3"] != iso3:
        raise CountryError("El código de country.json no coincide con el del paquete")
    names = set()
    for fname, text in files.items():
        stem, dot, ext = fname.rpartition(".")
        if fname == "country.json" or not dot or (
                not (ext == "csv" and DATASET_NAME.match(stem)) and fname not in JSON_FILES):
            raise CountryError(f"Fichero no permitido en un paquete: {fname!r}")
        if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_FILE_BYTES:
            raise CountryError(f"Contenido no válido o demasiado grande: {fname}")
        if ext == "csv":
            names.add(stem)
    if meta["default_dataset"] not in names:
        raise CountryError(f"La serie por defecto '{meta['default_dataset']}' no está en el paquete")
    target = country_dir(iso3, root)
    if target.exists() and not replace:
        raise CountryError(f"Ya hay datos guardados para {iso3}")
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".tmp-{iso3}-{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        for fname, text in files.items():
            (tmp / fname).write_text(text, encoding="utf-8")
        (tmp / "country.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n",
                                          encoding="utf-8")
        old = None
        if target.exists():
            old = root / f".old-{iso3}-{uuid.uuid4().hex}"
            os.rename(target, old)
        os.rename(tmp, target)
        if old is not None:
            shutil.rmtree(old)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return target


def delete_country(iso3: str, root: Path | None = None) -> int:
    """Borra el paquete de verdad (D-31: decisión del usuario). Devuelve los bytes liberados."""
    root = root or countries_root()
    d = country_dir(iso3, root)
    if not d.is_dir():
        raise CountryError(f"No hay datos guardados para {iso3}")
    freed = package_bytes(iso3, root)
    trash = root / f".del-{iso3}-{uuid.uuid4().hex}"
    os.rename(d, trash)                       # desaparece del registro de forma atómica
    shutil.rmtree(trash)
    return freed


def today() -> str:
    return dt.date.today().isoformat()


# --------------------------------------------------------------------------- área provisional
# Lo importado (descarga por ISO3 o CSV subido) queda en _staging/<token>/ hasta que el usuario
# lo guarda (commit_staging) o lo descarta (discard_staging). Se limpia lo que tenga más de un día.

STAGING = "_staging"
TOKEN = re.compile(r"^[0-9a-f]{32}$")
STAGING_TTL = 24 * 3600


def staging_dir(token: str, root: Path | None = None) -> Path:
    root = root or countries_root()
    if not isinstance(token, str) or not TOKEN.match(token):
        raise CountryError("Identificador de importación no válido")
    return _inside(root / STAGING / token, root)


def create_staging(meta: dict, files: dict[str, str], extra: dict | None = None,
                   root: Path | None = None) -> str:
    """Guarda un borrador (sin validar el esquema: el asistente lo completa). Devuelve el token."""
    root = root or countries_root()
    cleanup_staging(root)
    token = uuid.uuid4().hex
    d = root / STAGING / token
    d.mkdir(parents=True)
    for fname, text in files.items():
        stem, dot, ext = fname.rpartition(".")
        if not (dot and ext == "csv" and DATASET_NAME.match(stem)) and fname not in JSON_FILES[1:]:
            shutil.rmtree(d)
            raise CountryError(f"Fichero no permitido en un paquete: {fname!r}")
        if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_FILE_BYTES:
            shutil.rmtree(d)
            raise CountryError(f"Contenido no válido o demasiado grande: {fname}")
        (d / fname).write_text(text, encoding="utf-8")
    (d / "draft.json").write_text(json.dumps({"meta": meta, "extra": extra or {}},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    return token


def read_staging(token: str, root: Path | None = None) -> tuple[dict, dict[str, str], dict]:
    d = staging_dir(token, root)
    if not (d / "draft.json").is_file():
        raise CountryError("La importación ya no existe (se guardó, se descartó o caducó)")
    draft = json.loads((d / "draft.json").read_text(encoding="utf-8"))
    files = {f.name: f.read_text(encoding="utf-8") for f in sorted(d.iterdir())
             if f.is_file() and not f.is_symlink() and f.name != "draft.json"}
    return draft["meta"], files, draft.get("extra", {})


def update_staging(token: str, meta: dict | None = None, files: dict[str, str] | None = None,
                   root: Path | None = None, extra: dict | None = None) -> None:
    """Actualiza un borrador. `extra`, si se da, sustituye al guardado."""
    old_meta, old_files, old_extra = read_staging(token, root)
    extra = old_extra if extra is None else extra
    d = staging_dir(token, root)
    for fname, text in (files or {}).items():
        stem, dot, ext = fname.rpartition(".")
        if not (dot and ext == "csv" and DATASET_NAME.match(stem)) and fname not in JSON_FILES[1:]:
            raise CountryError(f"Fichero no permitido en un paquete: {fname!r}")
        (d / fname).write_text(text, encoding="utf-8")
    (d / "draft.json").write_text(json.dumps({"meta": meta if meta is not None else old_meta,
                                              "extra": extra}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")


def discard_staging(token: str, root: Path | None = None) -> None:
    d = staging_dir(token, root)
    if d.is_dir():
        shutil.rmtree(d)


def commit_staging(token: str, *, replace: bool = False, root: Path | None = None) -> Path:
    """Pasa el borrador a un paquete definitivo (write_country valida el esquema)."""
    meta, files, _ = read_staging(token, root)
    path = write_country(meta.get("iso3", ""), meta, files, replace=replace, root=root)
    discard_staging(token, root)
    return path


def cleanup_staging(root: Path | None = None, now: float | None = None) -> int:
    import time
    root = root or countries_root()
    base = root / STAGING
    if not base.is_dir():
        return 0
    now = now or time.time()
    n = 0
    for d in base.iterdir():
        if d.is_dir() and not d.is_symlink() and TOKEN.match(d.name) \
                and now - d.stat().st_mtime > STAGING_TTL:
            shutil.rmtree(d, ignore_errors=True)
            n += 1
    return n


# --------------------------------------------------------------------------- calibración (13.4)
PRESET_ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def write_calibration(iso3: str, text: str, root: Path | None = None) -> Path:
    """Escribe (de forma atómica) el preset del país en su paquete."""
    d = country_dir(iso3, root)
    if not (d / "country.json").is_file():
        raise CountryError(f"No hay datos guardados para {iso3}")
    data = json.loads(text)
    if not isinstance(data, dict) or not PRESET_ID.match(str(data.get("id", ""))):
        raise CountryError("Calibración no válida")
    tmp = d / f".calibration-{uuid.uuid4().hex}.tmp"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, d / "calibration.json")
    return d / "calibration.json"


def update_country_meta(iso3: str, changes: dict, root: Path | None = None) -> dict:
    """Cambia campos de country.json de un país guardado (de forma atómica) y lo devuelve.
    Un valor None quita el campo."""
    d = country_dir(iso3, root)
    meta = read_country(iso3, root)
    for k, v in changes.items():
        if k in ("iso3", "schema_version"):
            raise CountryError(f"Campo no editable: {k}")
        if v is None:
            meta.pop(k, None)
        else:
            meta[k] = v
    errs = check_country_meta(meta)
    if errs:
        raise CountryError("country.json no válido: " + "; ".join(errs))
    tmp = d / f".country-{uuid.uuid4().hex}.tmp"
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, d / "country.json")
    return meta


def delete_calibration(iso3: str, root: Path | None = None) -> bool:
    p = country_dir(iso3, root) / "calibration.json"
    if p.is_file():
        p.unlink()
        return True
    return False


def country_presets(root: Path | None = None) -> dict[str, Path]:
    """{id del preset: ruta de calibration.json} de los países que tienen calibración."""
    out = {}
    for c in list_countries(root):
        if not c["has_calibration"]:
            continue
        p = country_dir(c["iso3"], root) / "calibration.json"
        try:
            pid = json.loads(p.read_text(encoding="utf-8")).get("id")
        except (ValueError, OSError):
            continue
        if isinstance(pid, str) and PRESET_ID.match(pid) and pid not in out:
            out[pid] = p
    return out
