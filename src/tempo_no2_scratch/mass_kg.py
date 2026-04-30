"""Column (molec cm^-2) anomaly → kg NO2 per pixel — same math for all branches."""

from __future__ import annotations

import numpy as np

N_A = 6.02214076e23
M_NO2_KG_PER_MOL = 46.0055e-3


def column_anomaly_to_kg_per_pixel(
    delta_plume_column_molec_cm2: np.ndarray,
    pixel_area_m2: np.ndarray,
) -> np.ndarray:
    """
    delta_plume_column: excess column after background (and any f_p weighting you apply *before* this call).
    pixel_area_m2: same shape, each pixel footprint (m^2).
    Returns kg per pixel (same shape); non-finite where inputs non-finite.
    """
    area_cm2 = pixel_area_m2 * 1.0e4
    moles = delta_plume_column_molec_cm2 * area_cm2 / N_A
    return moles * M_NO2_KG_PER_MOL
