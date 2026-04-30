"""Plume: VCD background cascade (Eaton-compatible) and f_p·ΔVCD."""

from __future__ import annotations

import numpy as np

FP_NODATA = -9999.0
FP_EPS = 1e-6
FP_LOW = 0.05


def fp_valid_mask(fp: np.ndarray) -> np.ndarray:
    return np.isfinite(fp) & (fp >= 0.0) & (fp <= 1.0 + 1e-6) & ~np.isclose(fp, FP_NODATA)


def vcd_finite_mask(vcd: np.ndarray, nodata_out: float) -> np.ndarray:
    return np.isfinite(vcd) & (vcd > -1e20) & (vcd != nodata_out)


def masked_stats(values: np.ndarray, mask: np.ndarray) -> dict:
    """
    Summary statistics for ``values`` where ``mask`` is True and values are finite.
    Returns JSON-serializable floats / ints; empty mask yields None for stats.
    """
    m = mask & np.isfinite(values)
    if not m.any():
        return {
            "n": 0,
            "min": None,
            "max": None,
            "mean": None,
            "std": None,
        }
    v = values[m]
    return {
        "n": int(m.sum()),
        "min": float(np.min(v)),
        "max": float(np.max(v)),
        "mean": float(np.mean(v)),
        "std": float(np.std(v)),
    }


def vcd_background(
    vcd: np.ndarray,
    fp: np.ndarray,
    v_ok: np.ndarray,
    fp_ok: np.ndarray,
    fp_eps: float = FP_EPS,
    fp_low: float = FP_LOW,
) -> tuple[float, str]:
    """Scalar VCD_bg; cascade like Eaton delta_vcd_plume.py."""
    base = v_ok & fp_ok
    m0 = base & (fp <= fp_eps)
    if np.any(m0):
        return float(np.median(vcd[m0])), f"median where f_p <= {fp_eps}"
    m1 = base & (fp < fp_low)
    if np.any(m1):
        return float(np.median(vcd[m1])), f"median where f_p < {fp_low} (no strict non-plume pixels)"
    m2 = base
    if np.any(m2):
        return float(np.median(vcd[m2])), "median over all valid pixels (fallback — no low-f_p sample)"
    return float("nan"), "failed"
