"""Regrid native L2 fields to a reference GeoTIFF (Eaton-style)."""

from __future__ import annotations

import numpy as np
from scipy.interpolate import griddata


def _subsample(pts: np.ndarray, vals: np.ndarray, max_points: int, rng: np.random.Generator):
    n = pts.shape[0]
    if n <= max_points:
        return pts, vals
    idx = rng.choice(n, size=max_points, replace=False)
    return pts[idx], vals[idx]


def regrid_2d(
    src: np.ndarray,
    pts: np.ndarray,
    fill_value: float,
    dest_x: np.ndarray,
    dest_y: np.ndarray,
    max_points: int,
    seed: int,
) -> np.ndarray:
    """src (H,W) -> dest (h,w) using linear griddata."""
    vals = src.ravel().astype(np.float64)
    m = np.isfinite(vals)
    if np.isfinite(fill_value):
        m &= vals != fill_value
    p = pts[m]
    v = vals[m]
    fin = np.isfinite(p[:, 0]) & np.isfinite(p[:, 1]) & np.isfinite(v)
    p = p[fin]
    v = v[fin]
    rng = np.random.default_rng(seed)
    if p.shape[0] == 0:
        return np.full(dest_x.shape, np.nan, dtype=np.float64)
    p, v = _subsample(p, v, max_points, rng)
    if p.shape[0] == 0:
        return np.full(dest_x.shape, np.nan, dtype=np.float64)
    try:
        return griddata(p, v, (dest_x, dest_y), method="linear", fill_value=np.nan)
    except Exception:
        try:
            return griddata(p, v, (dest_x, dest_y), method="nearest", fill_value=np.nan)
        except Exception:
            return np.full(dest_x.shape, np.nan, dtype=np.float64)


def regrid_3d_stack(
    src: np.ndarray,
    pts: np.ndarray,
    fill_value: float,
    dest_x: np.ndarray,
    dest_y: np.ndarray,
    max_points: int,
    seed: int,
) -> np.ndarray:
    """src (H,W,K) -> (K,h,w)."""
    k = src.shape[2]
    out = np.empty((k, dest_x.shape[0], dest_x.shape[1]), dtype=np.float64)
    for i in range(k):
        out[i] = regrid_2d(src[:, :, i], pts, fill_value, dest_x, dest_y, max_points, seed + i)
    return out
