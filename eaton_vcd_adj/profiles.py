"""Unnormalized P_k' shapes on (H, W, 72) for troposphere normalization in amf_core."""

from __future__ import annotations

import numpy as np


def z_km_hydrostatic_isothermal(p_surface_hpa: np.ndarray, p_mid_hpa: np.ndarray) -> np.ndarray:
    """
    Crude H_km = Hs * log(ps / p) with Hs=8.3 km, for P_k' shapes in 'altitude' space.
    Not a flight-level product — consistent layer geometry for smoke demo profiles only.
    Hs, p in hPa, z in km; shape p_mid: (H,W,72), ps: (H,W)
    """
    h_km = 8.3
    ps = np.maximum(p_surface_hpa[..., np.newaxis], 1.0)
    pm = np.where(np.isfinite(p_mid_hpa), p_mid_hpa, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = h_km * np.log(np.clip(ps / pm, 1e-6, 1e9))
    return z


def gaussian_pressure(
    p_mid_hpa: np.ndarray,
    trop: np.ndarray,
    p_center_hpa: float,
    sigma_hpa: float,
) -> np.ndarray:
    """
    P_k' ∝ exp(-(p - p0)^2 / (2 sigma^2)) in troposphere; zeros outside `trop` before caller normalizes.
    """
    s = max(float(sigma_hpa), 1.0)
    d = (p_mid_hpa - float(p_center_hpa)) / s
    g = np.exp(-0.5 * d**2)
    g = np.where(trop, g, 0.0)
    g = np.where(np.isfinite(p_mid_hpa), g, 0.0)
    return g


def exponential_scale_height(
    z_km: np.ndarray,
    trop: np.ndarray,
    h_km: float,
) -> np.ndarray:
    """
    P_k' ∝ exp(-z / H) — surface-trapped-like (more mass low).
    """
    hk = max(float(h_km), 0.1)
    g = np.exp(-z_km / hk)
    g = np.where(trop, g, 0.0)
    g = np.where(np.isfinite(z_km), g, 0.0)
    return g


def gaussian_z(
    z_km: np.ndarray,
    trop: np.ndarray,
    z_peak_km: float,
    sigma_km: float,
) -> np.ndarray:
    """Elevated plume: Gaussian in z (km AGL from crude hydrostatic z)."""
    s = max(float(sigma_km), 0.01)
    d = (z_km - float(z_peak_km)) / s
    g = np.exp(-0.5 * d**2)
    g = np.where(trop, g, 0.0)
    g = np.where(np.isfinite(z_km), g, 0.0)
    return g
