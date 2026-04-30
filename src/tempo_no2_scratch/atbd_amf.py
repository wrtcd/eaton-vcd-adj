"""ATBD tropospheric AMF on native TEMPO swath — discrete sum_k W_k S_k c_k (see User Guide §3.3.3)."""

from __future__ import annotations

from pathlib import Path

import netCDF4 as nc
import numpy as np

T_SIGMA_K = 220.0
C1 = 0.00316
C2 = 3.39e-6


def _fill_value(var: nc.Variable) -> float:
    fv = getattr(var, "_FillValue", None)
    if fv is None:
        return np.nan
    return float(fv)


def apply_fill(var: nc.Variable, arr: np.ndarray) -> np.ndarray:
    fv = _fill_value(var)
    if np.isfinite(fv):
        arr = np.where(arr == fv, np.nan, arr)
    return arr


def read_eta(surface_pressure_var: nc.Variable) -> tuple[np.ndarray, np.ndarray]:
    eta_a = np.asarray(surface_pressure_var.Eta_A, dtype=np.float64)
    eta_b = np.asarray(surface_pressure_var.Eta_B, dtype=np.float64)
    if eta_a.size != eta_b.size or eta_a.size < 73:
        raise ValueError(f"Unexpected Eta_A/Eta_B length: {eta_a.size}, {eta_b.size}")
    return eta_a, eta_b


def layer_mid_pressure_hpa(ps_hpa: np.ndarray, eta_a: np.ndarray, eta_b: np.ndarray) -> np.ndarray:
    p_bot = eta_a[:-1] + ps_hpa[..., np.newaxis] * eta_b[:-1]
    p_top = eta_a[1:] + ps_hpa[..., np.newaxis] * eta_b[1:]
    return 0.5 * (p_bot + p_top)


def temperature_correction_c(t_kelvin: np.ndarray) -> np.ndarray:
    dt = t_kelvin - T_SIGMA_K
    return 1.0 - C1 * dt + C2 * (dt**2)


def troposphere_mask(p_mid_hpa: np.ndarray, ps_hpa: np.ndarray, p_trop_hpa: np.ndarray) -> np.ndarray:
    return (p_mid_hpa >= p_trop_hpa[..., np.newaxis]) & (p_mid_hpa <= ps_hpa[..., np.newaxis])


def _amf_from_shape(
    w: np.ndarray,
    n_partial_for_shape: np.ndarray,
    t_prof: np.ndarray,
    ps: np.ndarray,
    p_trop: np.ndarray,
    eta_a: np.ndarray,
    eta_b: np.ndarray,
) -> np.ndarray:
    """AMF_trop = sum_k W_k S_k c_k — S_k normalized partial columns in troposphere only."""
    h, wdt, nlev = w.shape
    if n_partial_for_shape.shape != (h, wdt, nlev) or t_prof.shape != (h, wdt, nlev):
        raise ValueError("W, n_partial_for_shape, temperature_profile shape mismatch")

    p_mid = layer_mid_pressure_hpa(ps, eta_a, eta_b)
    trop = troposphere_mask(p_mid, ps, p_trop)

    n_safe = np.where(np.isfinite(n_partial_for_shape) & trop, n_partial_for_shape, 0.0)
    n_sum = np.sum(n_safe, axis=2, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        s_layer = np.where(n_sum > 0, n_safe / n_sum, 0.0)

    c_layer = temperature_correction_c(t_prof)
    c_layer = np.where(np.isfinite(t_prof), c_layer, np.nan)

    a_layer = w * s_layer * c_layer
    a_layer = np.where(np.isfinite(a_layer) & trop, a_layer, 0.0)

    amf_trop = np.sum(a_layer, axis=2)
    return np.where(np.isfinite(ps) & np.isfinite(p_trop), amf_trop, np.nan)


def compute_amf_trop_native(ds: nc.Dataset) -> np.ndarray:
    """Return AMF_trop (mirror_step, xtrack) — NASA prior shape from ``gas_profile``."""
    sp_var = ds["support_data/surface_pressure"]
    eta_a, eta_b = read_eta(sp_var)

    w = np.asarray(ds["support_data/scattering_weights"][:], dtype=np.float64)
    n_partial = np.asarray(ds["support_data/gas_profile"][:], dtype=np.float64)
    t_prof = np.asarray(ds["support_data/temperature_profile"][:], dtype=np.float64)
    ps = np.asarray(ds["support_data/surface_pressure"][:], dtype=np.float64)
    p_trop = np.asarray(ds["support_data/tropopause_pressure"][:], dtype=np.float64)

    w = apply_fill(ds["support_data/scattering_weights"], w)
    n_partial = apply_fill(ds["support_data/gas_profile"], n_partial)
    t_prof = apply_fill(ds["support_data/temperature_profile"], t_prof)
    ps = apply_fill(ds["support_data/surface_pressure"], ps)
    p_trop = apply_fill(ds["support_data/tropopause_pressure"], p_trop)

    return _amf_from_shape(w, n_partial, t_prof, ps, p_trop, eta_a, eta_b)


def compute_amf_trop_native_adjusted(
    ds: nc.Dataset,
    *,
    layer_scale: np.ndarray | None = None,
    surface_boost: float = 1.0,
    surface_n_layers: int = 8,
) -> tuple[np.ndarray, dict]:
    """
    Tropospheric AMF with **replaced / scaled prior shape** (User Guide §3.3.3): same W and c(z),
    new normalized S_k from modified partial columns.

    - **layer_scale:** optional length-72 vector multiplied into ``gas_profile`` (then troposphere mask + renorm).
    - Else **surface_boost** applies to the **highest-index** ``surface_n_layers`` bins (GEOS-CF ordering:
      small index → upper air, large index → near surface).

    ``surface_boost=1`` and uniform ``layer_scale`` → matches ATBD AMF (up to float noise).
    """
    sp_var = ds["support_data/surface_pressure"]
    eta_a, eta_b = read_eta(sp_var)

    w = np.asarray(ds["support_data/scattering_weights"][:], dtype=np.float64)
    n_partial = np.asarray(ds["support_data/gas_profile"][:], dtype=np.float64)
    t_prof = np.asarray(ds["support_data/temperature_profile"][:], dtype=np.float64)
    ps = np.asarray(ds["support_data/surface_pressure"][:], dtype=np.float64)
    p_trop = np.asarray(ds["support_data/tropopause_pressure"][:], dtype=np.float64)

    w = apply_fill(ds["support_data/scattering_weights"], w)
    n_partial = apply_fill(ds["support_data/gas_profile"], n_partial)
    t_prof = apply_fill(ds["support_data/temperature_profile"], t_prof)
    ps = apply_fill(ds["support_data/surface_pressure"], ps)
    p_trop = apply_fill(ds["support_data/tropopause_pressure"], p_trop)

    h, wdt, nlev = w.shape
    if n_partial.shape != (h, wdt, nlev):
        raise ValueError("gas_profile shape mismatch")

    meta: dict = {
        "mode": "layer_scale" if layer_scale is not None else "surface_boost",
        "surface_boost": float(surface_boost),
        "surface_n_layers": int(surface_n_layers),
    }

    n_work = np.where(np.isfinite(n_partial), n_partial, np.nan)

    if layer_scale is not None:
        ls = np.asarray(layer_scale, dtype=np.float64).ravel()
        if ls.size != nlev:
            raise ValueError(f"layer_scale must have length {nlev}, got {ls.size}")
        n_work = n_work * ls.reshape(1, 1, nlev)
        meta["layer_scale_applied"] = True
        meta["layer_scale_length"] = int(ls.size)
    elif surface_boost != 1.0:
        if surface_n_layers < 1 or surface_n_layers > nlev:
            raise ValueError(f"surface_n_layers must be 1..{nlev}")
        sl = slice(nlev - surface_n_layers, nlev)
        n_work[..., sl] = n_work[..., sl] * float(surface_boost)

    amf = _amf_from_shape(w, n_work, t_prof, ps, p_trop, eta_a, eta_b)
    return amf, meta


def load_layer_scale_csv(path: Path) -> np.ndarray:
    """One weight per line (72 lines); ``#`` starts a comment line."""
    lines: list[float] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        lines.append(float(s.split(",")[0]))
    return np.array(lines, dtype=np.float64)
