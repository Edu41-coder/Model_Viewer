"""Coherencia entre country.json y las cabeceras de los CSV de un paquete (D-31).

country.json es la fuente de verdad de los valores del modelo (rupturas, inicio y α sugeridos,
Kalman con o sin Phillips, régimen). Al guardar un paquete se copian a las cabeceras de los CSV,
que es lo que leen engine/potential (vías B y C).
"""
from __future__ import annotations

from engine.potential.data import parse_period

# clave de la cabecera → función(meta, frecuencia) → texto o None (None = quitar la línea)
_HEADER_KEYS = {
    "rupturas": lambda m, f: ", ".join((m.get("breaks") or {}).get(f) or []) or None,
    "regimen": lambda m, f: (m.get("regime") or {}).get("note") or None,
    "inicio_sugerido": lambda m, f: (str(m["start_suggested"]) if m.get("start_suggested")
                                     and f == "anual" else None),
    "alpha_sugerido": lambda m, f: (f"{m['alpha_suggested']}" if m.get("alpha_suggested")
                                    is not None else None),
    "kalman_phillips": lambda m, f: (None if m.get("kalman_phillips") is None
                                     else ("si" if m["kalman_phillips"] else "no")),
}

_ANNUAL_ONLY_NEW = {"alpha_sugerido", "kalman_phillips"}


def csv_frequency(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("#") or not line.strip() or line.lower().startswith("periodo"):
            continue
        try:
            return parse_period(line.split(",")[0])[1]
        except ValueError:
            return None
    return None


def sync_header(text: str, meta: dict) -> str:
    """Reescribe en la cabecera del CSV las claves que dependen de country.json.

    Si el valor del CSV ya empieza por el de country.json (p. ej. «1990 (excluye …)»), se
    conserva tal cual, con su explicación."""
    freq = csv_frequency(text)
    if freq is None:
        return text
    lines = text.splitlines()
    head = [ln for ln in lines if ln.startswith("#")]
    body = [ln for ln in lines if not ln.startswith("#")]
    current = {}
    for ln in head:
        k, sep, v = ln[1:].partition(":")
        if sep:
            current[k.strip().lower()] = v.strip()
    out = []
    done = set()
    for ln in head:
        k, sep, v = ln[1:].partition(":")
        key = k.strip().lower()
        if sep and key in _HEADER_KEYS:
            want = _HEADER_KEYS[key](meta, freq)
            done.add(key)
            if want is None:
                continue
            old = v.strip()
            out.append(ln if old.split(" ")[0] == want.split(" ")[0] and key != "rupturas"
                       or old == want else f"# {key}: {want}")
        else:
            out.append(ln)
    for key, fn in _HEADER_KEYS.items():
        # α y Kalman solo se añaden a la serie anual (la trimestral no tiene K ni π); si un CSV
        # trimestral ya las trae, se sincronizan arriba
        if key not in done and (freq == "anual" or key not in _ANNUAL_ONLY_NEW):
            want = fn(meta, freq)
            if want is not None:
                out.append(f"# {key}: {want}")
    return "\n".join(out + body) + ("\n" if text.endswith("\n") else "")


def sync_files(meta: dict, files: dict[str, str]) -> dict[str, str]:
    return {n: (sync_header(t, meta) if n.endswith(".csv") else t) for n, t in files.items()}
