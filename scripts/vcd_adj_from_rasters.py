"""
VCD_adj = VCD_check * (AMF_ATBD / AMF_adj)

  with VCD_check = SCD/AMF_ATBD, same SCD: VCD_adj = SCD/AMF_adj

Pixelwise; invalid if any of the three is invalid/nodata or AMF_adj==0.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio

NODATA = -1.0e30


def _valid(a: np.ndarray, nodata: float | None) -> np.ndarray:
    ok = np.isfinite(a)
    if nodata is not None and np.isfinite(nodata) and (nodata == nodata):
        ok &= a != nodata
    ok &= a > -1e20
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="VCD_adj = VCD_check * (AMF_ATBD / AMF_adj).")
    ap.add_argument("--vcd-check", type=Path, required=True, help="VCD_check (e.g. SCD/AMF_ATBD) GeoTIFF")
    ap.add_argument("--amf-atbd", type=Path, required=True, help="Eaton tempo_amf_trop_atbd or equivalent")
    ap.add_argument("--amf-adj", type=Path, required=True, help="AMF from compute_amf_adj.py")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output VCD_adj GeoTIFF")
    ap.add_argument("--meta-json", type=Path, default=None, help="Optional JSON sidecar with paths and stats")
    args = ap.parse_args()

    for p, label in (
        (args.vcd_check, "vcd-check"),
        (args.amf_atbd, "amf-atbd"),
        (args.amf_adj, "amf-adj"),
    ):
        if not p.is_file():
            print(f"ERROR: {label} not found: {p}", file=sys.stderr)
            return 1

    with rasterio.open(args.vcd_check) as da:
        vcd = da.read(1).astype(np.float64)
        prof = da.profile.copy()
        tr = da.transform
        crs = da.crs
        h, w = da.height, da.width
        v_nd = da.nodata

    with rasterio.open(args.amf_atbd) as d1:
        a0 = d1.read(1).astype(np.float64)
        a0_nd = d1.nodata
        if d1.height != h or d1.width != w or d1.crs != crs or d1.transform != tr:
            print("ERROR: amf-atbd grid mismatch vs vcd-check", file=sys.stderr)
            return 1

    with rasterio.open(args.amf_adj) as d2:
        a1 = d2.read(1).astype(np.float64)
        a1_nd = d2.nodata
        if d2.height != h or d2.width != w or d2.crs != crs or d2.transform != tr:
            print("ERROR: amf-adj grid mismatch vs vcd-check", file=sys.stderr)
            return 1

    v_ok = _valid(vcd, v_nd)
    a0_ok = _valid(a0, a0_nd) & (a0 > 0)
    a1_ok = _valid(a1, a1_nd) & (a1 > 0)

    out = np.full_like(vcd, np.nan, dtype=np.float64)
    ok = v_ok & a0_ok & a1_ok
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(ok, vcd * (a0 / a1), np.nan)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    prof_out = {**prof, "dtype": "float32", "nodata": NODATA, "compress": "deflate", "count": 1}
    arr = np.where(np.isfinite(out), out, NODATA).astype(np.float32)
    with rasterio.open(args.output, "w", **prof_out) as dst:
        dst.write(arr, 1)
    n_ok = int(np.isfinite(out).sum())
    print(f"Wrote {args.output} (valid pixels: {n_ok} / {h * w})")

    if args.meta_json:
        meta = {
            "vcd_check": str(args.vcd_check.resolve()),
            "amf_atbd": str(args.amf_atbd.resolve()),
            "amf_adj": str(args.amf_adj.resolve()),
            "output": str(args.output.resolve()),
            "valid_pixels": n_ok,
            "formula": "VCD_adj = VCD_check * (AMF_ATBD / AMF_adj)",
        }
        args.meta_json.parent.mkdir(parents=True, exist_ok=True)
        args.meta_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"Wrote {args.meta_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
