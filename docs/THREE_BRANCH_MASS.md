# Three branches → mass (kg) — implementation spec (from frozen flowchart)

**Goal:** After co-registration on **UTM 11N**, produce **three** independent **tropospheric VCD** fields, then apply the **same** plume / background / footprint rules so each branch yields **NO₂ enhancement mass (kg per pixel)** and integrable **totals (kg or tonnes)**.

---

## Branch definitions (names align with slide)

| Branch | Tropospheric column input | Locked by |
|--------|---------------------------|-----------|
| **operational** | NASA L2 product field (e.g. `vertical_column_troposphere`) + **shared L2 screen** below | User Guide |
| **ATBD** | Reconstructed VCD from L2 `support_data` + ATBD layer AMF; **same L2 screen** | ATBD § + User Guide |
| **adjusted** | SCD with **your** tropospheric AMF (profile **P_k** replaces prior **S_k**); **same L2 screen** | Same SCD as ATBD path if using ratio method |

### Phase 1 (current scope)

**All three branches are implemented** in ``python -m tempo_no2_scratch.run_pipeline``:

- **operational** — product ``vertical_column_troposphere``  
- **ATBD** — ``VCD = SCD / AMF`` with ATBD prior shape (``gas_profile``)  
- **adjusted** — same SCD and scattering weights / temperature correction, but **modified tropospheric shape** for AMF: either a **CSV of 72 layer multipliers** (`--adjusted-layer-weights`) or **near-surface boost** (default ``--adjusted-surface-boost 2.0`` on the **8** highest-index layers, `--adjusted-surface-layers`). Use ``--no-adjusted`` to skip.

**Reference inputs locked for development:**

- L2 granule: `TEMPO_NO2_L2_V03_20250109T184504Z_S008G09.nc` (repo root).  
- Analysis grid / `f_p`: `tempo_fp_plume_utm11_clipped.tif` — **hand-drawn Planet plume** converted to **plume fraction** on UTM 11N (this raster **is** the plume definition; **no separate plume GeoTIFF**).  
  - **Nodata:** **`−9999`** (confirmed on disk); exclude from **VCD_bg**, **ΔVCD**, and mass. **Valid** pixels are **`f_p ∈ [0, 1]`** elsewhere on this file.
- **One L2 NetCDF granule per run** — no multi-granule merge in Phase 1.

## L2 screening (all branches)

Apply the **same** pixel mask when ingesting or warping L2 fields so the three branches stay comparable:

- **QA:** `product/main_data_quality_flag == 0` (good retrievals only; see User Guide Table 3.3).  
- **EFF:** `support_data/eff_cloud_fraction <= 0.3`.

**NetCDF fill / missing:** treat a pixel as invalid when the layer is **not finite** or equals **`_FillValue`** / **`missing_value`** from the variable attributes (in addition to QA and EFF). **Fill** and **quality screening** are complementary.

Any pixel failing either test is excluded (invalid / masked) for **operational**, **ATBD**, and **adjusted** before shared plume physics.

**No separate “screen” GeoTIFF** is required: valid pixels are defined **only** by **`main_data_quality_flag`** and **`eff_cloud_fraction`** from L2 (warped to the **`f_p`** grid like VCD). *Eaton’s optional `tempo_mask_screen_*.tif` is not part of this workflow unless you add it later.*

### Warp to `f_p` grid (resampling)

**Good practice:** use **`nearest`** for **discrete / integer layers** (e.g. **`main_data_quality_flag`**, any bitwise QA) so category values are not blended. Use **`bilinear`** for **continuous geophysical fields** (e.g. **`vertical_column_troposphere`**, **`eff_cloud_fraction`**, **`fitted_slant_column`**, AMFs, layer profiles). Apply the **same footprint** (reference **`f_p`** transform/CRS/shape) for every layer.

**QA after warp:** **`nearest`** resampling for **`main_data_quality_flag`** is **sufficient** — no extra “all neighbors must be good” or majority-vote rule unless you add one later.

## Parity rules (fair comparison)

1. **Same grid:** CRS, transform, height, width for all rasters in one run.  
2. **Same `f_p`:** One plume-fraction raster (from Planet path) warped to that grid.  
3. **Same L2 screen:** QA = 0 and EFF ≤ 0.3 for every branch (see above).  
4. **Same background rule:** **VCD_bg = median(VCD over non-plume pixels)** using **`f_p`** thresholds (**`fp_eps = 1e-6`**, fallback **`fp_low = 0.05`**) — same cascade as Eaton `delta_vcd_plume.py`; same logic for all branches.  
5. **Same plume weighting:** e.g. ΔVCD = VCD − VCD_bg; plume column = `f_p · ΔVCD` (or your exact recipe — **same** for all three).  
6. **Same mass conversion:** column (molec cm⁻²) × pixel area ÷ N_A × M_NO₂ → **kg**; only **VCD** differs by branch.

### Background mask (shared)

- **Source:** same as **`f_p`**: `tempo_fp_plume_utm11_clipped.tif` (Planet hand-drawn plume as fraction).
- **VCD_bg** uses the **same cascade as Eaton** `scripts/tempo/delta_vcd_plume.py` (median over valid pixels only, **`v_ok` ∧ `fp_ok`**):
  1. **Primary:** **`f_p ≤ fp_eps`** with **`fp_eps = 1e-6`** (non-plume / outside plume; absorbs tiny warp noise).
  2. **Fallback:** if no pixels qualify, **`f_p < fp_low`** with **`fp_low = 0.05`**.
  3. **Last resort:** median over **all** QA/EFF-valid cells with valid **`f_p`** in **[0, 1]** (document in sidecar if this path is used).

**Inside plume** for weighting **`f_p · ΔVCD`** is simply wherever **`f_p`** is valid and you apply the recipe; background **median** uses the rule above, not a separate binary raster.

## Outputs (per run)

**Root:** **`outputs/runs/<run_id>/`**, where **`<run_id>`** is the L2 granule stem (no `.nc`), e.g. `TEMPO_NO2_L2_V03_20250109T184504Z_S008G09`.

**Layout (final + all intermediates, ordered by stage logs):**

| Subfolder | Contents (examples) |
|-----------|---------------------|
| **`manifest.json`** (file in run root) | Input paths (`L2`, `f_p`), **`fp_eps`**, **`fp_low`**, **`nodata`** choices, resampling notes, tool versions, **`git_commit`** (full hash if repo and `git` available; **`git_dirty`** optional boolean). |
| **`01_l2_on_grid/`** | Every **warped** L2 layer used downstream on the **`f_p`** grid: **`main_data_quality_flag`**, **`eff_cloud_fraction`**, **`vertical_column_troposphere`**, **`fitted_slant_column`**, **`amf_troposphere`**, **`amf_stratosphere`**, other **`support_data`** scalars needed for ATBD, etc. |

**3-D fields (`scattering_weights`, `gas_profile`, …):** **do not** store full warped 3-D stacks by default (large, easy to get wrong). **Good practice for Phase 1:** build **ATBD** (AMF integral / VCD) **from the original L2** in memory, write only the **2-D** **`vcd_atbd_on_grid.tif`** (and any diagnostic scalars). Keep **one NetCDF path** in **`manifest.json`**. Add an optional debug export later only if you need layer-by-layer AMF checks.

| **`02_vcd_branches/`** | **`vcd_operational_on_grid.tif`** (copy or symlink from 01 if redundant), **`vcd_atbd_on_grid.tif`**, Phase 2: **`vcd_adjusted_on_grid.tif`**. |
| **`03_plume/`** | Per branch if useful: **`delta_vcd_*.tif`**, **`delta_vcd_plume_*.tif`** (`f_p·ΔVCD`), **`plume_meta_*.json`** (`vcd_bg`, method string, branch). |
| **`04_mass/`** | **`mass_kg_operational.tif`**, **`mass_kg_atbd.tif`**, **`mass_summary_*.json`**, Phase 2: adjusted mass. |

Add more named GeoTIFFs in **`01–03`** as needed so a run is **replayable** from **`manifest + folder contents** without rereading the original NetCDF.

- JSON sidecar **per branch** (e.g. under **`04_mass/`**, `mass_summary_operational.json`): at minimum **`total_kg_signed`**, **`total_kg_positive`** (sum over pixels where **mass > 0** only), **`n_pixels_valid`**, **`n_pixels_positive`**, plus paths, granule id, and metadata (**`nodata_value`**, CRS/transform note) as needed.

**Mass totals:** compute **`total_kg_*`** over **all QA/EFF-valid, `f_p`-valid** cells (not restricted to **`f_p > 0`**). Pixels with **`f_p == 0`** contribute **zero** mass by construction (**`f_p · ΔVCD`**). Optionally also report **`n_pixels_f_p_positive`** for context; it does not replace the primary totals.

### Output GeoTIFF conventions (good practice)

- **Continuous fields (VCD, EFF, slant columns, AMFs, ΔVCD, mass):** **`float32`**, invalid = **`−1.0e30`** with matching **`nodata`** in the profile. Use this for **every pipeline-written continuous** raster so masking stays one rule. **`f_p`** stays as provided (**`−9999`** nodata); combine masks in code, don’t reuse **`−9999`** on derived layers.  
- **Categorical / integer layers (e.g. warped `main_data_quality_flag`):** **`uint8`** with **`nodata = 255`** for invalid pixels (values **0–2** from the product; **255** = invalid / masked — avoids a float32 exception that wastes space and blurs “flag” semantics). Resample with **`nearest`** only.  
- **Sidecar JSON** should record **`nodata_value`**, **`dtype`**, and CRS/transform source per output where helpful.

## Implementation order

**Pipeline (`run_pipeline`)**

1. Ingest L2 + warp QA/EFF/VCD/scattering-based fields to **`f_p`** grid.  
2. **ATBD** AMF + **adjusted** AMF (custom shape) on native swath → warp **AMF** → **VCD = SCD / AMF** per branch.  
3. Shared **background + f_p** → Δ plume column (**three** branches unless `--no-adjusted`).  
4. **mass_from_column** → `mass_kg_operational.tif`, `mass_kg_atbd.tif`, `mass_kg_adjusted.tif` + JSON.

**Legacy phase note**

- Earlier “Phase 2” for adjusted is **done**; optional future work is richer **P_k** files or profile inversion — use ``--adjusted-layer-weights`` for explicit vectors.

*Frozen flowchart reference: slide v1 (three arrows into Column → Mass).*
