"""
Three tropospheric VCD rasters on the *same* grid — library stubs; **end-to-end** logic lives in
``tempo_no2_scratch.run_pipeline`` (CLI: ``python -m tempo_no2_scratch.run_pipeline``).

Call order (see docs/THREE_BRANCH_MASS.md):
  1. load_operational_vcd(...)
  2. build_vcd_atbd(...)
  3. build_vcd_adjusted(...)  # implemented in ``run_pipeline`` via ``compute_amf_trop_native_adjusted``
  4. apply_plume_physics(...)
  5. mass_kg.column_anomaly_to_kg_per_pixel(...)
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

import numpy as np


class Raster2D(Protocol):
    """2D float array + georef; replace with rasterio.DatasetReader in real code."""

    values: np.ndarray
    transform: tuple
    crs: str


def load_operational_vcd_utm11n(nc_or_tif: Path) -> np.ndarray:
    """TODO: warp NASA L2 tropospheric VCD to reference grid + QA."""
    raise NotImplementedError


def build_vcd_atbd(nc: Path, reference_profile) -> np.ndarray:
    """TODO: SCD / AMF_ATBD from support_data — see ATBD."""
    raise NotImplementedError


def build_vcd_adjusted(nc: Path, reference_profile, profile_name: str) -> np.ndarray:
    """Not used as an API; adjusted VCD is produced in ``run_pipeline`` (SCD / AMF with custom shape)."""
    raise NotImplementedError("Use tempo_no2_scratch.run_pipeline or compute_amf_trop_native_adjusted in atbd_amf.")


def apply_plume_physics(
    vcd_troposphere: np.ndarray,
    f_p: np.ndarray,
    screen: np.ndarray,
    vcd_bg_mask: np.ndarray,
) -> np.ndarray:
    """
    TODO: vcd_bg from median(vcd | f_p<=eps); delta = vcd - vcd_bg; return f_p * delta (or your recipe).
    screen: bool 2D keep; vcd_bg_mask: bool 2D pixels used for background statistic.
    """
    raise NotImplementedError
