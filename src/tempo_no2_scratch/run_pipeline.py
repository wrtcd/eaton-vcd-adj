"""Single-granule pipeline: L2 → warp to `f_p` grid → operational + ATBD → plume mass → `outputs/runs/...`."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import netCDF4 as nc
import numpy as np
import rasterio

from tempo_no2_scratch.atbd_amf import (
    apply_fill,
    compute_amf_trop_native,
    compute_amf_trop_native_adjusted,
    load_layer_scale_csv,
)
from tempo_no2_scratch.mass_kg import column_anomaly_to_kg_per_pixel
from tempo_no2_scratch.plume import FP_EPS, fp_valid_mask, masked_stats, vcd_background, vcd_finite_mask
from tempo_no2_scratch.regrid import regrid_2d
from tempo_no2_scratch.summary_csv import write_run_summary_csv

NODATA_FLOAT = -1.0e30
FP_NODATA = -9999.0
QA_UINT8_NODATA = 255

# Default project root for L2, plume raster, and ``outputs/runs``.
REPO_ROOT = Path(r"C:\Users\aeaturu\Desktop\WORK April 2026\tempo-no2-vcd-from-scratch")

_AMF_OPERATIONAL_L2_PATHS: tuple[str, ...] = (
    "support_data/amf_troposphere",
    "support_data/amf_trop",
    "product/amf_troposphere",
)


def _read_amf_operational_native(ds: nc.Dataset) -> tuple[np.ndarray | None, str | None]:
    """NASA tropospheric AMF field on the native swath, if present in this L2 file."""
    for path in _AMF_OPERATIONAL_L2_PATHS:
        try:
            var = ds[path]
        except (KeyError, OSError, IndexError):
            continue
        arr = np.asarray(var[:], dtype=np.float64)
        arr = apply_fill(var, arr)
        return arr, path
    return None, None


def _git_meta(repo_root: Path) -> dict:
    meta = {"git_commit": None, "git_dirty": None}
    try:
        r = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode == 0:
            meta["git_commit"] = r.stdout.strip()
        r2 = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r2.returncode == 0:
            meta["git_dirty"] = len(r2.stdout.strip()) > 0
    except (OSError, subprocess.SubprocessError):
        pass
    return meta


def _write_float32(path: Path, arr: np.ndarray, profile: dict) -> None:
    prof = profile.copy()
    prof.update(
        driver="GTiff",
        dtype="float32",
        nodata=NODATA_FLOAT,
        count=1,
        compress="deflate",
    )
    out = np.where(np.isfinite(arr), arr, NODATA_FLOAT).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(out, 1)


def _write_uint8_qa(path: Path, arr: np.ndarray, profile: dict) -> None:
    prof = profile.copy()
    prof.update(driver="GTiff", dtype="uint8", nodata=QA_UINT8_NODATA, count=1, compress="deflate")
    out = np.full(arr.shape, QA_UINT8_NODATA, dtype=np.uint8)
    fin = np.isfinite(arr)
    out[fin] = np.clip(np.round(arr[fin]), 0, 2).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(out, 1)


def run(
    l2_nc: Path,
    fp_path: Path,
    out_root: Path,
    *,
    repo_root: Path | None = None,
    max_points: int = 50_000,
    adjusted_layer_weights: Path | None = None,
    adjusted_surface_boost: float = 2.0,
    adjusted_surface_n_layers: int = 8,
    run_adjusted: bool = True,
) -> Path:
    repo_root = repo_root or REPO_ROOT
    run_id = l2_nc.stem
    run_dir = out_root / "runs" / run_id
    d01 = run_dir / "01_l2_on_grid"
    d02 = run_dir / "02_vcd_branches"
    d03 = run_dir / "03_plume"
    d04 = run_dir / "04_mass"
    run_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    with rasterio.open(fp_path) as ref:
        transform = ref.transform
        crs = ref.crs
        height, width = ref.height, ref.width
        fp = ref.read(1).astype(np.float64)
        fp_raster_nodata = ref.nodata

    if crs is None:
        raise SystemExit("Reference f_p raster has no CRS.")

    base_profile = {
        "driver": "GTiff",
        "width": width,
        "height": height,
        "crs": crs,
        "transform": transform,
    }

    ds = nc.Dataset(str(l2_nc))
    amf_op_native = None
    amf_op_l2_var = None
    try:
        lat = np.asarray(ds["geolocation/latitude"][:], dtype=np.float64)
        lon = np.asarray(ds["geolocation/longitude"][:], dtype=np.float64)

        vcd_op = np.asarray(ds["product/vertical_column_troposphere"][:], dtype=np.float64)
        vcd_op = apply_fill(ds["product/vertical_column_troposphere"], vcd_op)
        qa = np.asarray(ds["product/main_data_quality_flag"][:], dtype=np.float64)
        qa = apply_fill(ds["product/main_data_quality_flag"], qa)
        eff = np.asarray(ds["support_data/eff_cloud_fraction"][:], dtype=np.float64)
        eff = apply_fill(ds["support_data/eff_cloud_fraction"], eff)

        scd = np.asarray(ds["support_data/fitted_slant_column"][:], dtype=np.float64)
        scd = apply_fill(ds["support_data/fitted_slant_column"], scd)

        amf_native = compute_amf_trop_native(ds)
        amf_op_native, amf_op_l2_var = _read_amf_operational_native(ds)

        layer_scale = None
        if adjusted_layer_weights is not None:
            if not adjusted_layer_weights.is_file():
                raise SystemExit(f"Layer weights file not found: {adjusted_layer_weights}")
            layer_scale = load_layer_scale_csv(adjusted_layer_weights)

        if run_adjusted:
            amf_adj_native, adjusted_meta = compute_amf_trop_native_adjusted(
                ds,
                layer_scale=layer_scale,
                surface_boost=adjusted_surface_boost if layer_scale is None else 1.0,
                surface_n_layers=adjusted_surface_n_layers,
            )
            if layer_scale is not None:
                adjusted_meta["layer_weights_path"] = str(adjusted_layer_weights.resolve())
        else:
            amf_adj_native = None
            adjusted_meta = {"skipped": True}

    finally:
        ds.close()

    print("Regridding 2-D fields to f_p grid…")
    seeds = {"qa": 41, "eff": 42, "vcd_op": 43, "scd": 44, "amf": 45}
    qa_r = regrid_2d(
        qa, lon, lat, transform, crs, height, width,
        max_points=max_points, seed=seeds["qa"], method="nearest",
    )
    eff_r = regrid_2d(
        eff, lon, lat, transform, crs, height, width,
        max_points=max_points, seed=seeds["eff"], method="linear",
    )
    vcd_op_r = regrid_2d(
        vcd_op, lon, lat, transform, crs, height, width,
        max_points=max_points, seed=seeds["vcd_op"], method="linear",
    )
    scd_r = regrid_2d(
        scd, lon, lat, transform, crs, height, width,
        max_points=max_points, seed=seeds["scd"], method="linear",
    )
    amf_r = regrid_2d(
        amf_native, lon, lat, transform, crs, height, width,
        max_points=max_points, seed=seeds["amf"], method="linear",
    )

    amf_op_r = None
    if amf_op_native is not None:
        amf_op_r = regrid_2d(
            amf_op_native, lon, lat, transform, crs, height, width,
            max_points=max_points, seed=46, method="linear",
        )

    amf_adj_r = None
    vcd_adj_r = None
    if run_adjusted:
        amf_adj_r = regrid_2d(
            amf_adj_native, lon, lat, transform, crs, height, width,
            max_points=max_points, seed=47, method="linear",
        )

    with np.errstate(invalid="ignore", divide="ignore"):
        vcd_atbd_r = np.where(
            np.isfinite(scd_r) & np.isfinite(amf_r) & (amf_r > 0),
            scd_r / amf_r,
            np.nan,
        )
    if run_adjusted:
        with np.errstate(invalid="ignore", divide="ignore"):
            vcd_adj_r = np.where(
                np.isfinite(scd_r) & np.isfinite(amf_adj_r) & (amf_adj_r > 0),
                scd_r / amf_adj_r,
                np.nan,
            )

    fp_ok = fp_valid_mask(fp)
    if fp_raster_nodata is not None and np.isfinite(fp_raster_nodata):
        fp_ok &= ~np.isclose(fp, float(fp_raster_nodata))

    l2_ok = (
        np.isfinite(qa_r)
        & np.isfinite(eff_r)
        & (np.round(qa_r) == 0)
        & (eff_r <= 0.3)
    )

    v_ok_op = vcd_finite_mask(vcd_op_r, NODATA_FLOAT) & l2_ok & fp_ok
    v_ok_atbd = vcd_finite_mask(vcd_atbd_r, NODATA_FLOAT) & l2_ok & fp_ok
    v_ok_adj = (
        vcd_finite_mask(vcd_adj_r, NODATA_FLOAT) & l2_ok & fp_ok
        if run_adjusted and vcd_adj_r is not None
        else None
    )

    _write_uint8_qa(d01 / "main_data_quality_flag_on_grid.tif", qa_r, base_profile)
    _write_float32(d01 / "eff_cloud_fraction_on_grid.tif", eff_r, base_profile)
    _write_float32(d01 / "vertical_column_troposphere_on_grid.tif", vcd_op_r, base_profile)
    _write_float32(d01 / "fitted_slant_column_on_grid.tif", scd_r, base_profile)
    _write_float32(d01 / "amf_troposphere_atbd_on_grid.tif", amf_r, base_profile)
    if amf_op_r is not None:
        _write_float32(d01 / "amf_troposphere_operational_on_grid.tif", amf_op_r, base_profile)
    if run_adjusted and amf_adj_r is not None:
        _write_float32(d01 / "amf_troposphere_adjusted_on_grid.tif", amf_adj_r, base_profile)

    _write_float32(d02 / "vcd_operational_on_grid.tif", vcd_op_r, base_profile)
    _write_float32(d02 / "vcd_atbd_on_grid.tif", vcd_atbd_r, base_profile)
    if run_adjusted and vcd_adj_r is not None:
        _write_float32(d02 / "vcd_adjusted_on_grid.tif", vcd_adj_r, base_profile)

    area_m2 = np.abs(transform.a * transform.e) * np.ones((height, width), dtype=np.float64)

    mask_definition = (
        "main_data_quality_flag==0 AND eff_cloud_fraction<=0.3 AND branch tropospheric VCD finite "
        "AND plume_fraction f_p valid in [0,1]"
    )

    branch_jobs: list[tuple[str, np.ndarray, np.ndarray, np.ndarray | None, str]] = [
        ("operational", vcd_op_r, v_ok_op, amf_op_r, "nas_l2_tropospheric_amf"),
        ("atbd", vcd_atbd_r, v_ok_atbd, amf_r, "recomputed_atbd_gas_profile_shape"),
    ]
    if run_adjusted and v_ok_adj is not None:
        branch_jobs.append(
            ("adjusted", vcd_adj_r, v_ok_adj, amf_adj_r, "recomputed_adjusted_gas_profile_shape"),
        )

    summaries = {}
    csv_rows: list[dict[str, object]] = []

    for branch, vcd, v_ok, amf_for_stats, amf_kind in branch_jobs:
        vcd_bg, bg_method = vcd_background(vcd, fp, v_ok, fp_ok)
        use = v_ok
        delta = np.where(use, vcd - vcd_bg, np.nan)
        delta_plume = np.where(use, fp * delta, np.nan)
        mass = column_anomaly_to_kg_per_pixel(delta_plume, area_m2)

        _write_float32(d03 / f"delta_vcd_{branch}.tif", delta, base_profile)
        _write_float32(d03 / f"delta_vcd_plume_{branch}.tif", delta_plume, base_profile)
        _write_float32(d04 / f"mass_kg_{branch}.tif", mass, base_profile)

        fin_m = np.isfinite(mass) & use

        amf_st = (
            masked_stats(amf_for_stats, use)
            if amf_for_stats is not None
            else {"n": 0, "min": None, "max": None, "mean": None, "std": None}
        )
        amf_diag: dict = {
            **amf_st,
            "kind": amf_kind,
        }
        if branch == "operational":
            amf_diag["l2_variable_path"] = amf_op_l2_var
            if amf_for_stats is None:
                amf_diag["note"] = f"no_l2_field_matched_paths_{list(_AMF_OPERATIONAL_L2_PATHS)}"
        use_plume = use & (fp > FP_EPS)
        if np.any(use_plume):
            plume_where_fp = {
                "n_pixels": int(use_plume.sum()),
                "delta_vcd_plume_molec_cm2": masked_stats(delta_plume, use_plume),
                "mass_kg_per_pixel": masked_stats(mass, use_plume),
                "plume_fraction_fp": masked_stats(fp, use_plume),
            }
        else:
            plume_where_fp = {
                "n_pixels": 0,
                "note": f"no pixels on branch mask with f_p > {FP_EPS}",
            }

        summary = {
            "branch": branch,
            "vcd_bg_molecules_cm2": vcd_bg,
            "vcd_bg_method": bg_method,
            "total_kg_signed": float(np.nansum(np.where(use, mass, np.nan))) if np.any(use) else float("nan"),
            "total_kg_positive": float(np.nansum(mass[fin_m & (mass > 0)])) if fin_m.any() else 0.0,
            "n_pixels_valid": int(use.sum()),
            "n_pixels_positive": int((fin_m & (mass > 0)).sum()),
            "n_pixels_fp_positive": int((fp_ok & (fp > 0)).sum()),
            "valid_mask_definition": mask_definition,
            "on_valid_mask": {
                "tropospheric_vcd_molec_cm2": masked_stats(vcd, use),
                "amf_troposphere": amf_diag,
                "fitted_slant_column_molec_cm2": masked_stats(scd_r, use),
                "delta_vcd_molec_cm2": masked_stats(delta, use),
                "delta_vcd_plume_molec_cm2": masked_stats(delta_plume, use),
                "mass_kg_per_pixel": masked_stats(mass, use),
                "plume_fraction_fp": masked_stats(fp, use),
            },
            "where_f_p_gt_eps": plume_where_fp,
        }
        summaries[branch] = summary

        om = summary["on_valid_mask"]
        vstat = om["tropospheric_vcd_molec_cm2"]
        ast = om["amf_troposphere"]
        dstat = om["delta_vcd_molec_cm2"]
        dp = om["delta_vcd_plume_molec_cm2"]
        mstat = om["mass_kg_per_pixel"]
        sstat = om["fitted_slant_column_molec_cm2"]
        csv_rows.append(
            {
                "branch": branch,
                "vcd_trop_min": vstat["min"],
                "vcd_trop_max": vstat["max"],
                "vcd_trop_mean": vstat["mean"],
                "vcd_trop_std": vstat["std"],
                "vcd_trop_n": vstat["n"],
                "amf_min": ast["min"],
                "amf_max": ast["max"],
                "amf_mean": ast["mean"],
                "amf_std": ast["std"],
                "amf_n": ast["n"],
                "amf_kind": ast["kind"],
                "amf_l2_variable_path": ast.get("l2_variable_path"),
                "scd_molec_cm2_min": sstat["min"],
                "scd_molec_cm2_max": sstat["max"],
                "scd_molec_cm2_mean": sstat["mean"],
                "delta_vcd_min": dstat["min"],
                "delta_vcd_max": dstat["max"],
                "delta_vcd_mean": dstat["mean"],
                "delta_vcd_plume_min": dp["min"],
                "delta_vcd_plume_max": dp["max"],
                "delta_vcd_plume_mean": dp["mean"],
                "mass_kg_px_min": mstat["min"],
                "mass_kg_px_max": mstat["max"],
                "mass_kg_px_mean": mstat["mean"],
                "vcd_bg_molec_cm2": vcd_bg,
                "total_kg_signed": summary["total_kg_signed"],
                "total_kg_positive": summary["total_kg_positive"],
                "n_pixels_valid": summary["n_pixels_valid"],
            }
        )

        with open(d04 / f"mass_summary_{branch}.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        plume_meta = {
            "branch": branch,
            "vcd_bg_molecules_cm2": vcd_bg,
            "vcd_bg_method": bg_method,
            "fp_eps": 1e-6,
            "fp_low_fallback": 0.05,
            "fp_path": str(fp_path.resolve()),
            "l2_path": str(l2_nc.resolve()),
            "on_valid_mask_stats": summary["on_valid_mask"],
            "where_f_p_gt_eps": summary["where_f_p_gt_eps"],
        }
        if branch == "adjusted" and adjusted_meta:
            plume_meta["adjusted_profile"] = dict(adjusted_meta)
        with open(d03 / f"plume_meta_{branch}.json", "w", encoding="utf-8") as f:
            json.dump(plume_meta, f, indent=2)

    csv_under_mass = d04 / "run_summary.csv"
    csv_run_root = run_dir / "run_summary.csv"
    if csv_rows:
        write_run_summary_csv(csv_rows, csv_under_mass)
        write_run_summary_csv(csv_rows, csv_run_root)

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "l2_nc": str(l2_nc.resolve()),
        "fp_geotiff": str(fp_path.resolve()),
        "nodata_float_outputs": NODATA_FLOAT,
        "fp_nodata": FP_NODATA,
        "eff_cloud_max": 0.3,
        "qa_good_value": 0,
        "fp_eps": 1e-6,
        "fp_low_fallback": 0.05,
        "regrid_max_points": max_points,
        "resampling": {"qa": "nearest", "continuous": "linear"},
        "valid_mask_definition": mask_definition,
        "amf_operational_l2_search_paths": list(_AMF_OPERATIONAL_L2_PATHS),
        "amf_operational_l2_variable_used": amf_op_l2_var,
        "adjusted_profile": adjusted_meta,
        **(_git_meta(repo_root)),
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "summaries": summaries,
        "run_summary_csv": str(csv_under_mass.resolve()) if csv_rows else None,
        "run_summary_csv_run_root": str(csv_run_root.resolve()) if csv_rows else None,
    }
    with open(run_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Wrote run directory: {run_dir}")
    if csv_rows:
        print(f"  run_summary.csv (table): {csv_run_root}")
        print(f"  run_summary.csv (copy):  {csv_under_mass}")
    for br, s in summaries.items():
        print(f"  {br}: total_kg_signed={s['total_kg_signed']:.6g} total_kg_positive={s['total_kg_positive']:.6g}")
    return run_dir


def main(argv: list[str] | None = None) -> int:
    root = REPO_ROOT
    ap = argparse.ArgumentParser(
        description="TEMPO NO2: operational, ATBD, and adjusted (custom AMF shape) VCD → plume mass.",
    )
    ap.add_argument(
        "--l2",
        type=Path,
        default=root / "TEMPO_NO2_L2_V03_20250109T184504Z_S008G09.nc",
    )
    ap.add_argument(
        "--fp",
        type=Path,
        default=root / "tempo_fp_plume_utm11_clipped.tif",
    )
    ap.add_argument("--out-root", type=Path, default=root / "outputs")
    ap.add_argument("--max-points", type=int, default=50_000)
    ap.add_argument(
        "--adjusted-layer-weights",
        type=Path,
        default=None,
        help="CSV: one multiplier per line for 72 layers (overrides surface boost).",
    )
    ap.add_argument(
        "--adjusted-surface-boost",
        type=float,
        default=2.0,
        help="Multiply near-surface layers' partial columns before AMF (default 2.0). Ignored if CSV set.",
    )
    ap.add_argument(
        "--adjusted-surface-layers",
        type=int,
        default=8,
        help="Number of highest-index (near-surface) layers to boost when not using CSV.",
    )
    ap.add_argument("--no-adjusted", action="store_true", help="Skip adjusted branch.")
    args = ap.parse_args(argv)

    if not args.l2.is_file():
        print(f"ERROR: L2 file not found: {args.l2}", file=sys.stderr)
        return 1
    if not args.fp.is_file():
        print(f"ERROR: f_p file not found: {args.fp}", file=sys.stderr)
        return 1

    run(
        args.l2,
        args.fp,
        args.out_root,
        repo_root=root,
        max_points=args.max_points,
        adjusted_layer_weights=args.adjusted_layer_weights,
        adjusted_surface_boost=args.adjusted_surface_boost,
        adjusted_surface_n_layers=args.adjusted_surface_layers,
        run_adjusted=not args.no_adjusted,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
