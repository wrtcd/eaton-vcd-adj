"""
Tropospheric AMF from TEMPO ATBD §3.1.3 structure:
  AMF = sum_k W_k * P_k * c_k
with P_k a normalized weight in the troposphere (replaces prior S_k from gas_profile).

Math aligned with Eaton's amf_atbd_from_tempo.py (native grid).
"""

from __future__ import annotations

import numpy as np
import netCDF4 as nc

# ATBD temperature correction, Eq. (18) style
T_SIGMA_K = 220.0
C1 = 0.00316
C2 = 3.39e-6


def get_fill_value(var: nc.Variable) -> float:
    """Exposed for scripts comparing to L2 fields."""
    return _fill_value_impl(var)


def _fill_value_impl(var: nc.Variable) -> float:
    fv = getattr(var, "_FillValue", None)
    if fv is None:
        return np.nan
    return float(fv)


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


def troposphere_mask(
    p_mid_hpa: np.ndarray,
    ps_hpa: np.ndarray,
    p_trop_hpa: np.ndarray,
) -> np.ndarray:
    return (p_mid_hpa >= p_trop_hpa[..., np.newaxis]) & (p_mid_hpa <= ps_hpa[..., np.newaxis])


def normalize_troposphere_shape(
    p_unnorm: np.ndarray,
    trop: np.ndarray,
) -> np.ndarray:
    """
    p_unnorm, trop: (H, W, 72). Produces P_k in [0,1] summing to 1 in troposphere.
    """
    p_safe = np.where(np.isfinite(p_unnorm) & trop, np.maximum(p_unnorm, 0.0), 0.0)
    p_sum = np.sum(p_safe, axis=2, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        p_layer = np.where(p_sum > 0, p_safe / p_sum, 0.0)
    return p_layer


def gas_profile_to_shape_layer(
    n_partial: np.ndarray,
    trop: np.ndarray,
) -> np.ndarray:
    """NASA prior: same as S_k in Eaton ATBD path (normalized partial columns in trop)."""
    n_safe = np.where(np.isfinite(n_partial) & trop, n_partial, 0.0)
    n_sum = np.sum(n_safe, axis=2, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n_sum > 0, n_safe / n_sum, 0.0)


def compute_amf_trop(
    w: np.ndarray,
    p_layer: np.ndarray,
    t_prof: np.ndarray,
    p_mid: np.ndarray,
    trop: np.ndarray,
    ps_hpa: np.ndarray,
    p_trop_hpa: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """
    w, p_layer, t_prof, p_mid: (H, W, 72). troposphere mask from ps_hpa, p_trop.
    amf = sum W * P * c (troposphere only in a_layer; zero elsewhere).
    """
    c_layer = temperature_correction_c(t_prof)
    c_layer = np.where(np.isfinite(t_prof), c_layer, np.nan)

    a_layer = w * p_layer * c_layer
    a_layer = np.where(np.isfinite(a_layer) & trop, a_layer, 0.0)

    amf_trop = np.sum(a_layer, axis=2)
    amf_trop = np.where(np.isfinite(ps_hpa) & np.isfinite(p_trop_hpa), amf_trop, np.nan)
    return amf_trop, a_layer


def apply_netcdf_fills(
    ds: nc.Dataset, name: str, arr: np.ndarray, group: str = "support_data"
) -> np.ndarray:
    v = ds[group][name]
    fv = _fill_value_impl(v)
    if np.isfinite(fv):
        return np.where(arr == fv, np.nan, arr)
    return arr
