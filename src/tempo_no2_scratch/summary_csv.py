"""Build flattened ``run_summary.csv`` rows from ``mass_summary_*.json``."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def flat_row_from_mass_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """One table row for a branch; supports legacy JSON (no ``on_valid_mask``)."""
    branch = summary["branch"]
    if "on_valid_mask" not in summary:
        return {
            "format": "legacy_minimal",
            "branch": branch,
            "vcd_bg_molecules_cm2": summary.get("vcd_bg_molecules_cm2"),
            "vcd_bg_method": summary.get("vcd_bg_method"),
            "total_kg_signed": summary.get("total_kg_signed"),
            "total_kg_positive": summary.get("total_kg_positive"),
            "n_pixels_valid": summary.get("n_pixels_valid"),
            "n_pixels_positive": summary.get("n_pixels_positive"),
            "n_pixels_fp_positive": summary.get("n_pixels_fp_positive"),
        }

    om = summary["on_valid_mask"]
    vstat = om["tropospheric_vcd_molec_cm2"]
    ast = om["amf_troposphere"]
    dstat = om["delta_vcd_molec_cm2"]
    dp = om["delta_vcd_plume_molec_cm2"]
    mstat = om["mass_kg_per_pixel"]
    sstat = om["fitted_slant_column_molec_cm2"]
    return {
        "format": "full",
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
        "vcd_bg_molecules_cm2": summary.get("vcd_bg_molecules_cm2"),
        "total_kg_signed": summary.get("total_kg_signed"),
        "total_kg_positive": summary.get("total_kg_positive"),
        "n_pixels_valid": summary.get("n_pixels_valid"),
    }


def write_run_summary_csv(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def rebuild_run_summary_csv(mass_dir_or_run_dir: Path) -> tuple[Path, Path] | None:
    """
    Read ``mass_summary_*.json`` under ``04_mass`` (or resolve from a run directory).

    Returns paths ``(csv_in_04_mass, csv_in_run_root)`` if any summaries found.
    """
    p = mass_dir_or_run_dir.resolve()
    mass_dir = p / "04_mass" if (p / "04_mass").is_dir() else p
    paths = sorted(mass_dir.glob("mass_summary_*.json"))
    if not paths:
        return None
    rows = []
    for jp in paths:
        with jp.open(encoding="utf-8") as f:
            rows.append(flat_row_from_mass_summary(json.load(f)))

    run_root = mass_dir.parent if mass_dir.name == "04_mass" else mass_dir
    out_mass = mass_dir / "run_summary.csv"
    out_root = run_root / "run_summary.csv"
    write_run_summary_csv(rows, out_mass)
    write_run_summary_csv(rows, out_root)
    return out_mass, out_root
