# Eaton VCD — custom profile AMF (`AMF_adj`)

This is a **standalone Cursor project** that implements the **smoke / custom vertical profile** path next to the main [eaton](https://github.com/wrtcd/eaton) plume pipeline.

## Relationship to `eaton/`

- **Data:** Point scripts at the same TEMPO L2 NetCDF and warped reference GeoTIFFs you use in `eaton` (see defaults below).
- **Math:** Tropospheric AMF follows the TEMPO NO₂ ATBD (§3.1.3):  
  **\( \mathrm{AMF}_{\mathrm{trop}} = \sum_k W_k\,S_k\,c_k \)** with **\(S_k\)** a **normalized** prior in the troposphere.  
  Here, **\(S_k\)** from **`gas_profile`** is replaced by **normalized \(P_k\)** (your smoke or model shape).

## Roadmap (science)

| Step | What |
|------|------|
| 1 | Read **\(W_k\)** (`scattering_weights`), **\(c_k\)** from **`temperature_profile`**, layer geometry from hybrid **η** and **`surface_pressure` / `tropopause_pressure`**. |
| 2 | Build **unnormalized** \(P_k'\) on the 72 L2 layers (e.g. Gaussian in pressure, exponential in **z** from \(p\), or columns from WRF/GEOS/lidar). |
| 3 | Mask **troposphere**; **normalize** so \(\sum_{k \in \mathrm{trop}} P_k = 1\) per pixel. |
| 4 | **\(\mathrm{AMF}_{\mathrm{adj}} = \sum_k W_k P_k c_k\)**. |
| 5a | **\(\mathrm{VCD}_{\mathrm{adj}} = \mathrm{SCD} / \mathrm{AMF}_{\mathrm{adj}}\)** with **`fitted_slant_column`** as SCD, **or** |
| 5b | If you already have **\(\mathrm{VCD}_{\mathrm{check}} = \mathrm{SCD}/\mathrm{AMF}_{\mathrm{ATBD}}\)**: **\(\mathrm{VCD}_{\mathrm{adj}} = \mathrm{VCD}_{\mathrm{check}} \times (\mathrm{AMF}_{\mathrm{ATBD}} / \mathrm{AMF}_{\mathrm{adj}})\)**. |

Larger plume-appropriate **AMF** (elevated mass) → **smaller** VCD; lower/shallower **AMF** → **larger** VCD, holding SCD fixed.

## Layout

| Path | Role |
|------|------|
| `eaton_vcd_adj/amf_core.py` | Troposphere mask, \(c_k\), **\(P_k\)** norm, **\(\sum W P c\)**. |
| `eaton_vcd_adj/profiles.py` | Example **\(P_k'\)**: Gaussian in pressure, exponential in **z** (rough \(p\!\to\!z\)). |
| `eaton_vcd_adj/regrid.py` | Native L2 → reference GeoTIFF (same idea as `eaton/scripts/tempo/amf_atbd_from_tempo.py`). |
| `scripts/compute_amf_adj.py` | NetCDF in → **\(\mathrm{AMF}_{\mathrm{adj}}\)** GeoTIFF on the reference grid. |
| `scripts/vcd_adj_from_rasters.py` | **VCD_check**, **AMF_ATBD**, **AMF_adj** rasters → **VCD_adj**. |

## Setup

```text
cd "c:\Users\aeaturu\Desktop\WORK April 2026\eaton-vcd-adj"
py -3 -m venv .venv
.\.venv\Scripts\activate
py -3 -m pip install -U pip
py -3 -m pip install -e .
```

Copy or symlink TEMPO products under a path you own; the defaults assume a sibling **eaton** repo with `data/tempo/*.nc` and `step-by-step/03 tempo/*.tif`.

## Commands

**Custom AMF (Gaussian in pressure, troposphere only)**

```text
py -3 scripts\compute_amf_adj.py ^
  --nc "..\eaton\data\tempo\YOUR_FILE.nc" ^
  --reference "..\eaton\step-by-step\03 tempo\tempo_vcd_troposphere_utm11_clipped.tif" ^
  --profile gaussian-pressure --p-center 800 --p-sigma 50
```

**NASA prior (same math as `eaton` ATBD, for cross-check)**

```text
py -3 scripts\compute_amf_adj.py --nc "..\eaton\data\tempo\YOUR_FILE.nc" --profile nasa --out-amf nasa_atbd_check.tif
```

**VCD from three rasters (ratio method)**

```text
py -3 scripts\vcd_adj_from_rasters.py ^
  --vcd-check "..\eaton\step-by-step\06 vcd check\tempo_vcd_check_scd_over_amf_trop.tif" ^
  --amf-atbd "..\eaton\step-by-step\05 amf adj\tempo_amf_trop_atbd.tif" ^
  --amf-adj "output\tempo_amf_trop_adj.tif" ^
  -o "output\vcd_adj.tif"
```

## References

- TEMPO NO₂ ATBD §3.1.3: [NASA ASDC PDF](https://asdc.larc.nasa.gov/documents/tempo/ATBD_TEMPO_NO2.pdf)  
- Parent pipeline notes: `eaton/docs/pipeline-assumptions.md`  

## License

Same spirit as the parent project; attribute NASA/TEMPO product terms when distributing outputs.
