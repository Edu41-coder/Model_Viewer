"""Parámetros, shocks y coeficientes compuestos comunes (docs/model_spec.md, tabla inicial).

Todos los valores en fracciones decimales (D-08). Los nombres coinciden con
engine/calibrations/symbols.json y con el motor JavaScript.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

CALIBRATIONS = Path(__file__).resolve().parents[1] / "calibrations"


@dataclass(frozen=True)
class Params:
    # --- largo plazo / ratios a Y^P
    Y_P: float = 1.0
    c_lr: float = 0.65
    psi: float = 0.18
    gamma: float = 0.15
    x: float = 0.0
    im: float = 0.0
    r_bar: float = 0.02
    pi_star: float = 0.03
    pi_ext_bar: float | None = None   # None → pi_star
    tau: float = 0.15
    tau_cyc: float | None = None      # None → tau (paper: el mismo τ)
    # --- hogares e inversión
    sigma_cyc: float = 0.7
    phi_Ir: float = -0.6
    # --- sector externo
    eta_x: float = 0.0
    eta_im: float = 0.0
    im_cyc: float = 0.0
    nu: float = 0.0
    # --- política monetaria y oferta
    beta_pi: float = 1.5
    beta_gap: float = 0.5
    beta_efp: float = 1.0
    eta: float = 0.7
    theta: float = 0.0
    # --- extensiones (modelo ampliado / dinámica; Etapa 3)
    phi_Cr: float = 0.0
    phi_Icyc: float = 0.0
    g_cyc: float = 0.0
    spread_0: float = 0.0
    spread_gap: float = 0.0
    spread_policy: float = 0.0
    spread_efp: float = 0.0     # coeficiente de efp en el spread (1 en la hoja ampliada; D-19)
    rho_smooth: float = 0.0

    @property
    def tau_c(self) -> float:
        return self.tau if self.tau_cyc is None else self.tau_cyc

    @property
    def pi_ext(self) -> float:
        return self.pi_star if self.pi_ext_bar is None else self.pi_ext_bar

    def with_(self, **kw) -> "Params":
        return replace(self, **kw)


PARAM_NAMES = {f.name for f in fields(Params)}

# Extensiones del modelo ampliado: solo las resuelve engine.model.expanded (modo flexible).
EXTENSION_PARAMS = ("phi_Cr", "phi_Icyc", "g_cyc", "spread_0", "spread_gap",
                    "spread_policy", "spread_efp", "rho_smooth")


@dataclass(frozen=True)
class Shocks:
    gp: float = 0.0          # gasto público, % de Y^P
    tp: float = 0.0          # impuesto puntual, % de Y^P
    ss: float = 0.0          # oferta, % de Y^P (>0 = abarata costes)
    pie_gap: float = 0.0     # π^e − π*
    r_disc: float = 0.0      # desviación discrecional de la regla de Taylor
    efp: float = 0.0         # presiones financieras externas (total directo)
    r_ext_dev: float = 0.0   # r^EXT − r̄^EXT (se suma a efp)
    rp_dev: float = 0.0      # rp − rp̄ (se suma a efp)
    ln_tt: float = 0.0       # ln TT (total directo)
    px_dev: float = 0.0      # ln P^X (se suma a ln TT)
    pim_dev: float = 0.0     # ln P^IM (se resta de ln TT)
    pi_ext_gap: float = 0.0  # inflación externa (modo fijo)
    dd_c: float = 0.0        # shock de consumo (modelo ampliado)
    dd_i: float = 0.0        # shock de inversión (modelo ampliado)
    ka: float = 0.0          # flujos de la cuenta financiera, % de Y^P (<0 = salida); se
                             # convierte en efp con −ka/(∂nx/∂efp) (hoja ampliada W22, J127; D-30)
    fx_res: float = 0.0      # variación de reservas por intervención cambiaria, % de Y^P;
                             # solo afecta a las cuentas satélite (balanza de pagos; D-30)

    @property
    def efp_total(self) -> float:
        """efp = (r^EXT − r̄^EXT) + (rp − rp̄)  (p. 19), más el valor directo."""
        return self.efp + self.r_ext_dev + self.rp_dev

    @property
    def ln_tt_total(self) -> float:
        """ln TT = ln P^X − ln P^IM  (22–23), más el valor directo."""
        return self.ln_tt + self.px_dev - self.pim_dev

    @classmethod
    def from_dict(cls, d: dict | None) -> "Shocks":
        d = d or {}
        unknown = set(d) - {f.name for f in fields(cls)}
        if unknown:
            raise KeyError(f"Shocks desconocidos: {sorted(unknown)}")
        return cls(**{k: float(v) for k, v in d.items()})


_PRESET_ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def _static_ids() -> list[str]:
    return sorted(f.stem for f in CALIBRATIONS.glob("*.json") if f.stem != "symbols")


def _country_presets() -> dict:
    """Presets de los países guardados (D-31): storage/countries/<ISO3>/calibration.json."""
    from engine.countries.registry import country_presets
    static = set(_static_ids())
    return {k: v for k, v in country_presets().items() if k not in static}


def preset_ids() -> list[str]:
    """Presets fijos (engine/calibrations) más los de los países con calibración."""
    return _static_ids() + sorted(_country_presets())


def load_preset(preset_id: str) -> dict:
    """Carga un preset. El identificador se valida contra la lista de presets existentes
    (llega desde la web: no se permite construir rutas arbitrarias)."""
    if not isinstance(preset_id, str) or not _PRESET_ID.match(preset_id):
        raise KeyError(f"Preset desconocido: {preset_id!r}")
    if preset_id in _static_ids():
        return json.loads((CALIBRATIONS / f"{preset_id}.json").read_text(encoding="utf-8"))
    path = _country_presets().get(preset_id)
    if path is None:
        raise KeyError(f"Preset desconocido: {preset_id!r}")
    return json.loads(path.read_text(encoding="utf-8"))


def params_from_preset(preset_id: str, **overrides) -> Params:
    """Construye Params con los valores de un preset; ignora los parámetros que solo
    describen el estado estacionario (A_N, L, …), que usa engine.model.steady_state."""
    p = load_preset(preset_id)
    vals = {k: e["value"] for k, e in p["params"].items() if k in PARAM_NAMES}
    vals.update(overrides)
    return Params(**vals)


@dataclass(frozen=True)
class Coeffs:
    """Coeficientes compuestos (tabla inicial de model_spec y §2)."""
    mpc: float          # 1 − σ_cyc
    sig_tilde_cyc: float  # 1 − mpc·(1 − τ_cyc)
    k: float            # 1 − mpc(1 − τ_cyc) + im_cyc   (D-15)
    eta_nx: float       # η_x − η_im
    eta_nx_t: float     # η_x(1 − ν) + η_im ν
    D: float            # φ_Ir − η_nx
    b_RRpi: float
    b_RRgap: float
    b_RRss: float
    b_RRefp: float      # (β_π − 1)θ + β_efp


def coeffs(p: Params) -> Coeffs:
    mpc = 1.0 - p.sigma_cyc
    sig_t = 1.0 - mpc * (1.0 - p.tau_c)
    eta_nx = p.eta_x - p.eta_im
    return Coeffs(
        mpc=mpc,
        sig_tilde_cyc=sig_t,
        k=sig_t + p.im_cyc,
        eta_nx=eta_nx,
        eta_nx_t=p.eta_x * (1.0 - p.nu) + p.eta_im * p.nu,
        D=p.phi_Ir - eta_nx,
        b_RRpi=p.beta_pi,
        b_RRgap=(p.beta_pi - 1.0) / p.eta + p.beta_gap,
        b_RRss=(p.beta_pi - 1.0) / p.eta,
        b_RRefp=(p.beta_pi - 1.0) * p.theta + p.beta_efp,
    )


def require_no_extensions(p: Params, s: Shocks) -> None:
    active = [n for n in EXTENSION_PARAMS if getattr(p, n) != 0.0]
    if s.dd_c or s.dd_i:
        active.append("dd_c/dd_i")
    if s.ka:
        active.append("ka (cuenta de capital)")
    if active:
        raise NotImplementedError(
            "Extensiones del modelo ampliado (" + ", ".join(active) + ") solo disponibles "
            "con tipo de cambio flexible (engine.model.expanded)")


def as_dict(obj) -> dict:
    return {f.name: getattr(obj, f.name) for f in fields(obj)}


@dataclass
class Notice:
    """Aviso de restricción (D-09: se avisa sin bloquear)."""
    code: str
    message: str
    value: float | None = None
    severity: str = "warning"
    ref: str = field(default="")

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "value": self.value,
                "severity": self.severity, "ref": self.ref}
