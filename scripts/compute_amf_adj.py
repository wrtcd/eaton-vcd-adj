"""
Compute tropospheric AMF_adj = sum W_k * P_k * c_k on the reference UTM grid.

Profiles:
  - nasa: P_k = normalized gas_profile in troposphere (ATBD prior, parity with Eaton)
  - gaussian-pressure: P_k' then normalized in troposphere
  - exponential-z: exp(-z/H) in crude z from pressure
  - gaussian-z: elevated Gaussian in z
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import netCDF4 as nc
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import xy as transform_xy

# package on PYTHONPATH: pip install -e .
_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from eaton_vcd_adj import amf_core
from eaton_vcd_adj import profiles
from eaton_vcd_adj import regrid as rg


def _eaton_default() -> Path:
    p = _REPO.parent / "eaton"
    if p.is_dir():
        return p
    return Path(os.environ.get("EATON_ROOT", "")) if os.environ.get("EATON_ROOT") else p


def main() -> int:
    ed = _eaton_default()
    d_nc = ed / "data" / "tempo"
    d03 = ed / "step-by-step" / "03 tempo"

    ap = argparse.ArgumentParser(description="TEMPO AMF_adj = sum W*P*c with custom P (troposphere).")
    ap.add_argument("--nc", type=Path, help="TEMPO NO2 L2 NetCDF", default=None)
    ap.add_argument("--reference", type=Path, help="Reference GeoTIFF (CRS/transform/size)", default=None)
    ap.add_argument(
        "--profile",
        choices=("nasa", "gaussian-pressure", "exponential-z", "gaussian-z"),
        default="gaussian-pressure",
    )
    ap.add_argument("--p-center", type=float, default=800.0, help="hPa, gaussian-pressure center")
    ap.add_argument("--p-sigma", type=float, default=50.0, help="hPa, gaussian width")
    ap.add_argument("--h-scale", type=float, default=1.0, help="km, exponential-z scale height H")
    ap.add_argument("--z-peak", type=float, default=2.0, help="km, gaussian-z plume height")
    ap.add_argument("--z-sigma", type=float, default=0.5, help="km, gaussian-z thickness")
    ap.add_argument("--out-dir", type=Path, default=_REPO / "output", help="Output directory")
    ap.add_argument("-o", "--out-amf", type=Path, default=None, help="Output filename (one-band AMF)")
    ap.add_argument("--max-points", type=int, default=50_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--screen",
        type=Path,
        default=None,
        help="uint8 QA mask 1=keep. Default: EATON/03 tempo/tempo_mask_screen_utm11_clipped.tif if present",
    )
    ap.add_argument("--no-screen", action="store_true")
    ap.add_argument("--compare-product", action="store_true", help="Log native recompute vs L2 amf_troposphere (nasa only meaningful)")
    args = ap.parse_args()

    nc_path = args.nc
    if nc_path is None:
        cand = list(d_nc.glob("TEMPO_NO2_L2_V03_*.nc")) if d_nc.is_dir() else []
        if len(cand) == 1:
            nc_path = cand[0]
        else:
            print("ERROR: pass --nc PATH or place exactly one TEMPO_NO2_L2_V03_*.nc in EATON_ROOT/data/tempo", file=sys.stderr)
            return 1

    ref = args.reference
    if ref is None or not Path(ref).is_file():
        ref = d03 / "tempo_vcd_troposphere_utm11_clipped.tif"
    ref = Path(ref)
    if not ref.is_file():
        print(f"ERROR: reference GeoTIFF not found: {ref}", file=sys.stderr)
        return 1
    if not Path(nc_path).is_file():
        print(f"ERROR: NetCDF not found: {nc_path}", file=sys.stderr)
        return 1

    with rasterio.open(ref) as r:
        crs = r.crs
        transform = r.transform
        height, width = r.height, r.width
        if crs is None:
            print("ERROR: reference has no CRS", file=sys.stderr)
            return 1

    ds = nc.Dataset(str(nc_path))
    sp_var = ds["support_data/surface_pressure"]
    eta_a, eta_b = amf_core.read_eta(sp_var)

    w = np.asarray(ds["support_data/scattering_weights"][:], dtype=np.float64)
    n_partial = np.asarray(ds["support_data/gas_profile"][:], dtype=np.float64)
    t_prof = np.asarray(ds["support_data/temperature_profile"][:], dtype=np.float64)
    ps = np.asarray(ds["support_data/surface_pressure"][:], dtype=np.float64)
    p_trop = np.asarray(ds["support_data/tropopause_pressure"][:], dtype=np.float64)
    lat = np.asarray(ds["geolocation/latitude"][:], dtype=np.float64)
    lon = np.asarray(ds["geolocation/longitude"][:], dtype=np.float64)

    w = amf_core.apply_netcdf_fills(ds, "scattering_weights", w)
    n_partial = amf_core.apply_netcdf_fills(ds, "gas_profile", n_partial)
    t_prof = amf_core.apply_netcdf_fills(ds, "temperature_profile", t_prof)
    ps = amf_core.apply_netcdf_fills(ds, "surface_pressure", ps)
    p_trop = amf_core.apply_netcdf_fills(ds, "tropopause_pressure", p_trop)

    p_mid = amf_core.layer_mid_pressure_hpa(ps, eta_a, eta_b)
    trop = amf_core.troposphere_mask(p_mid, ps, p_trop)

    if args.profile == "nasa":
        p_layer = amf_core.gas_profile_to_shape_layer(n_partial, trop)
    elif args.profile == "gaussian-pressure":
        p_raw = profiles.gaussian_pressure(p_mid, trop, args.p_center, args.p_sigma)
        p_layer = amf_core.normalize_troposphere_shape(p_raw, trop)
    elif args.profile == "exponential-z":
        z = profiles.z_km_hydrostatic_isothermal(ps, p_mid)
        p_raw = profiles.exponential_scale_height(z, trop, args.h_scale)
        p_layer = amf_core.normalize_troposphere_shape(p_raw, trop)
    else:  # gaussian-z
        z = profiles.z_km_hydrostatic_isothermal(ps, p_mid)
        p_raw = profiles.gaussian_z(z, trop, args.z_peak, args.z_sigma)
        p_layer = amf_core.normalize_troposphere_shape(p_raw, trop)

    amf_native, _a_layer = amf_core.compute_amf_trop(w, p_layer, t_prof, p_mid, trop, ps, p_trop)

    if args.compare_product:
        if "amf_troposphere" in ds["support_data"].variables:
            amf_prod = np.asarray(ds["support_data/amf_troposphere"][:], dtype=np.float64)
            v = ds["support_data/amf_troposphere"]
            fv = amf_core.get_fill_value(v)
            if np.isfinite(fv):
                amf_prod = np.where(amf_prod == fv, np.nan, amf_prod)
            m = np.isfinite(amf_native) & np.isfinite(amf_prod) & (amf_prod > 0) & (amf_native > 0)
            if np.any(m):
                ratio = amf_native[m] / amf_prod[m]
                print("Native grid vs product amf_troposphere (for reference):")
                print(f"  median recompute/prod: {float(np.median(ratio)):.4f}")
        else:
            print("No amf_troposphere in file for --compare-product")

    ds.close()

    # Regrid
    trans = Transformer.from_crs("EPSG:4326", crs.to_string(), always_xy=True)
    src_x, src_y = trans.transform(lon, lat)
    pts = np.column_stack([src_x.ravel(), src_y.ravel()])

    rows, cols = np.meshgrid(np.arange(height), np.arange(width), indexing="ij")
    dest_x, dest_y = transform_xy(transform, rows, cols, offset="center")
    dest_x = np.asarray(dest_x, dtype=np.float64).reshape(height, width)
    dest_y = np.asarray(dest_y, dtype=np.float64).reshape(height, width)

    t0 = time.perf_counter()
    fill_nat = np.nan
    amf_r = rg.regrid_2d(amf_native, pts, fill_nat, dest_x, dest_y, args.max_points, args.seed)
    print(f"Regridded AMF_adj in {time.perf_counter() - t0:.1f}s (profile={args.profile})")

    out_nodata = -1.0e30
    screen_arr: np.ndarray | None = None
    if not args.no_screen:
        sc = args.screen
        if sc is None and (d03 / "tempo_mask_screen_utm11_clipped.tif").is_file():
            sc = d03 / "tempo_mask_screen_utm11_clipped.tif"
        if sc and Path(sc).is_file():
            with rasterio.open(sc) as sm:
                if sm.width != width or sm.height != height:
                    print(f"ERROR: screen size {sm.width}x{sm.height} != {width}x{height}", file=sys.stderr)
                    return 1
                if sm.crs != crs:
                    print("ERROR: screen CRS mismatch", file=sys.stderr)
                    return 1
                screen_arr = sm.read(1) > 0
            amf_r = np.where(screen_arr, amf_r, np.nan)
            print(f"Applied screen: {Path(sc).name}")
        else:
            print("Note: no screen — outputs not QA filtered.")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_name = args.out_amf
    if out_name is None:
        tag = args.profile if args.profile != "gaussian-pressure" else f"gp{int(args.p_center)}"
        out_name = args.out_dir / f"tempo_amf_trop_adj_{tag}.tif"
    else:
        out_name = Path(out_name)
        if out_name.parent == Path("."):
            out_name = args.out_dir / out_name.name

    prof = {
        "driver": "GTiff",
        "width": width,
        "height": height,
        "count": 1,
        "dtype": "float32",
        "crs": crs,
        "transform": transform,
        "nodata": out_nodata,
        "compress": "deflate",
    }
    with rasterio.open(out_name, "w", **prof) as dst:
        wrt = np.where(np.isnan(amf_r), out_nodata, amf_r).astype(np.float32)
        dst.write(wrt, 1)
    print(f"Wrote {out_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
