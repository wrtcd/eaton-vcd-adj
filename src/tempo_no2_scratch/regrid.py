"""Regrid native swath (lon/lat) to reference GeoTIFF grid via scipy — Eaton-compatible."""

from __future__ import annotations

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import xy as transform_xy
from scipy.interpolate import griddata


def _subsample(
    pts: np.ndarray,
    vals: np.ndarray,
    max_points: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray]:
    n = pts.shape[0]
    if n <= max_points:
        return pts, vals
    idx = rng.choice(n, size=max_points, replace=False)
    return pts[idx], vals[idx]


def regrid_2d(
    src: np.ndarray,
    lon: np.ndarray,
    lat: np.ndarray,
    ref_transform: rasterio.Affine,
    ref_crs: rasterio.crs.CRS,
    height: int,
    width: int,
    *,
    max_points: int = 50_000,
    seed: int = 42,
    method: str = "linear",
) -> np.ndarray:
    """src, lon, lat same 2D shape -> (height, width) on reference grid."""
    if src.shape != lon.shape or src.shape != lat.shape:
        raise ValueError("src, lon, lat shape mismatch")

    transformer = Transformer.from_crs("EPSG:4326", ref_crs.to_string(), always_xy=True)
    src_x, src_y = transformer.transform(lon, lat)
    pts = np.column_stack([np.asarray(src_x).ravel(), np.asarray(src_y).ravel()])

    rows, cols = np.meshgrid(np.arange(height), np.arange(width), indexing="ij")
    dest_x, dest_y = transform_xy(ref_transform, rows, cols, offset="center")
    dest_x = np.asarray(dest_x, dtype=np.float64).reshape(height, width)
    dest_y = np.asarray(dest_y, dtype=np.float64).reshape(height, width)

    vals = src.ravel().astype(np.float64)
    m = np.isfinite(vals)
    p = pts[m]
    v = vals[m]
    fin = np.isfinite(p[:, 0]) & np.isfinite(p[:, 1]) & np.isfinite(v)
    p = p[fin]
    v = v[fin]
    rng = np.random.default_rng(seed)
    if p.shape[0] == 0:
        return np.full((height, width), np.nan, dtype=np.float64)
    p, v = _subsample(p, v, max_points, rng)
    if p.shape[0] == 0:
        return np.full((height, width), np.nan, dtype=np.float64)

    try:
        return griddata(p, v, (dest_x, dest_y), method=method, fill_value=np.nan)
    except Exception:
        if method != "nearest":
            return griddata(p, v, (dest_x, dest_y), method="nearest", fill_value=np.nan)
        raise
