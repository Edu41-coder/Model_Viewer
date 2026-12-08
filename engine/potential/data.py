"""Series históricas para la vía C (sección 5): lectura de CSV con metadatos en la cabecera.

Formato (docs/model_spec.md §6):

    # titulo: PIB real de Bolivia
    # fuente: INE Bolivia — https://...
    # fecha_descarga: 2026-12-01
    # frecuencia: trimestral            (anual | trimestral)
    # sintetico: no                     (si → la interfaz lo etiqueta como SINTÉTICO)
    # rupturas: 2011Q4, 2025Q4          (opcional: cambios de régimen, D-14)
    # unidades: Y en millones de Bs de 1990; pi, pi_e, i en fracción anual; ...
    periodo,Y,pi,pi_e,i,K,I,L,...
    1995Q1,5012.3,...

Periodos: "1995" (anual) o "1995Q1" (trimestral). Celdas vacías → NaN.
Los conjuntos se identifican por "samples/<nombre>" (datos de ejemplo de data/samples) o por
"countries/<ISO3>/<nombre>" (paquetes de país de storage/countries, D-31; engine/countries) y
solo se aceptan los que existen: nunca rutas del usuario.
"""
from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from engine.countries import registry

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "data" / "samples"
_DATASET_ID = re.compile(r"^(samples/[A-Za-z0-9_\-]{1,80}|countries/[A-Z]{3}/[a-z0-9_]{1,40})$")
_PERIOD = re.compile(r"^(\d{4})(?:[Qq]([1-4]))?$")
PERIODS_PER_YEAR = {"anual": 1, "trimestral": 4}


@dataclass
class Dataset:
    id: str
    meta: dict
    periods: list[str]
    t: np.ndarray                       # tiempo decimal: 1995.0, 1995.25, …
    frequency: str                      # "anual" | "trimestral"
    columns: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def synthetic(self) -> bool:
        return str(self.meta.get("sintetico", "no")).strip().lower() in ("si", "sí", "yes", "true", "1")

    @property
    def per_year(self) -> int:
        return PERIODS_PER_YEAR[self.frequency]

    def breaks(self) -> list[float]:
        raw = self.meta.get("rupturas", "")
        return [parse_period(b.strip())[0] for b in raw.split(",") if b.strip()]

    @property
    def country(self) -> dict | None:
        """{"iso3", "name"} si el conjunto pertenece a un paquete de país (D-31)."""
        if self.id.startswith("countries/"):
            iso3 = self.id.split("/")[1]
            try:
                name = registry.read_country(iso3).get("name", iso3)
            except (ValueError, OSError):
                name = iso3
            return {"iso3": iso3, "name": name}
        return None

    def describe(self) -> dict:
        return {"id": self.id, "meta": self.meta, "synthetic": self.synthetic,
                "country": self.country,
                "frequency": self.frequency, "n": len(self.periods),
                "first": self.periods[0], "last": self.periods[-1],
                "columns": sorted(self.columns), "breaks": self.meta.get("rupturas", "")}


def parse_period(s: str) -> tuple[float, str]:
    m = _PERIOD.match(s.strip())
    if not m:
        raise ValueError(f"Periodo no válido: {s!r} (se espera 1995 o 1995Q1)")
    year, q = int(m.group(1)), m.group(2)
    if q is None:
        return float(year), "anual"
    return year + (int(q) - 1) / 4.0, "trimestral"


def _to_float(x: str) -> float:
    x = (x or "").strip().replace(" ", "")
    if x == "" or x.upper() in ("NA", "NAN", "..", "-"):
        return math.nan
    return float(x)


def parse_csv(text: str, dataset_id: str = "inline") -> Dataset:
    meta, rows = {}, []
    for line in text.splitlines():
        if line.startswith("#"):
            key, sep, val = line[1:].partition(":")
            if sep:
                meta[key.strip().lower()] = val.strip()
        elif line.strip():
            rows.append(line)
    reader = list(csv.reader(io.StringIO("\n".join(rows))))
    if len(reader) < 2:
        raise ValueError("El CSV no tiene datos")
    header = [h.strip() for h in reader[0]]
    if header[0].lower() not in ("periodo", "period", "fecha", "year", "año"):
        raise ValueError("La primera columna debe llamarse 'periodo'")
    periods, t, freqs = [], [], set()
    cols = {h: [] for h in header[1:]}
    for r in reader[1:]:
        tt, fr = parse_period(r[0])
        periods.append(r[0].strip().upper())
        t.append(tt)
        freqs.add(fr)
        for h, v in zip(header[1:], r[1:] + [""] * (len(header) - len(r))):
            cols[h].append(_to_float(v))
    if len(freqs) != 1:
        raise ValueError("Mezcla de periodos anuales y trimestrales")
    freq = freqs.pop()
    declared = meta.get("frecuencia")
    if declared and declared not in PERIODS_PER_YEAR:
        raise ValueError(f"Frecuencia desconocida: {declared!r}")
    if declared and declared != freq:
        raise ValueError(f"La cabecera declara frecuencia {declared!r} pero los periodos son {freq!r}")
    t_arr = np.array(t)
    step = 1.0 / PERIODS_PER_YEAR[freq]
    if np.any(np.abs(np.diff(t_arr) - step) > 1e-9):
        raise ValueError("Los periodos deben ser consecutivos y estar ordenados")
    return Dataset(id=dataset_id, meta=meta, periods=periods, t=t_arr, frequency=freq,
                   columns={h: np.array(v, dtype=float) for h, v in cols.items()})


def list_datasets() -> list[str]:
    """Países guardados primero (serie por defecto de cada uno delante) y después los ejemplos."""
    out = []
    for c in registry.list_countries():
        names = sorted(c["datasets"], key=lambda n: (n != c["default_dataset"], n))
        out += [f"countries/{c['iso3']}/{n}" for n in names]
    if SAMPLES.is_dir():
        out += [f"samples/{f.stem}" for f in sorted(SAMPLES.glob("*.csv"))]
    return out


def load_dataset(dataset_id: str) -> Dataset:
    """Carga un conjunto por identificador validado contra la lista de ficheros existentes."""
    if not isinstance(dataset_id, str) or not _DATASET_ID.match(dataset_id) \
            or dataset_id not in list_datasets():
        raise KeyError(f"Conjunto de datos desconocido: {dataset_id!r}")
    if dataset_id.startswith("countries/"):
        _, iso3, name = dataset_id.split("/")
        path = registry.dataset_path(iso3, name)
    else:
        path = SAMPLES / f"{dataset_id.split('/')[1]}.csv"
    return parse_csv(path.read_text(encoding="utf-8"), dataset_id)


def dataset_from_request(req: dict) -> Dataset:
    """{"dataset": id} o {"series": {"periodo": [...], "Y": [...], ...}, "meta": {...}}."""
    if req.get("dataset"):
        return load_dataset(req["dataset"])
    series = req.get("series")
    if not isinstance(series, dict) or "periodo" not in series:
        raise ValueError("Falta 'dataset' o 'series' con la columna 'periodo'")
    meta = {str(k).lower(): str(v) for k, v in (req.get("meta") or {}).items()}
    names = [k for k in series if k != "periodo"]
    lines = [f"# {k}: {v}" for k, v in meta.items()]
    lines.append(",".join(["periodo"] + names))
    for k, per in enumerate(series["periodo"]):
        vals = []
        for n in names:
            v = series[n][k]
            vals.append("" if v is None else repr(float(v)))
        lines.append(",".join([str(per)] + vals))
    return parse_csv("\n".join(lines), "inline")


def contiguous(y: np.ndarray, name: str = "Y") -> slice:
    """Tramo sin huecos: se recortan los NaN iniciales y finales; un hueco interior es error."""
    ok = np.isfinite(y)
    if not ok.any():
        raise ValueError(f"La serie {name} está vacía")
    a = int(np.argmax(ok))
    b = len(y) - int(np.argmax(ok[::-1]))
    if not ok[a:b].all():
        raise ValueError(f"La serie {name} tiene huecos interiores: complétalos o recorta el periodo")
    return slice(a, b)
