# Simple pipeline story (for slides / hand-drawn flowchart)

**One sentence:** Co-register **PlanetScope** smoke information with **TEMPO** on **UTM zone 11N**, derive **plume fraction**, run **three tropospheric column pathways**, then use the **same column→mass** recipe for each pathway so results stay comparable.

---

## Ordered steps (top → bottom)

1. **PlanetScope** — high-resolution imagery for the fire / plume area.  
2. **Time match** — pick scenes **close in time** to the **TEMPO** overpass you use (document the clock offset).  
3. **Smoke mask** — from PlanetScope (your spectral / threshold / classification rules).  
4. **Plume fraction `f_p`** — map **0–1** on the Planet grid, warped to the **same** analysis grid as TEMPO (fraction “how plume-like” per coarse pixel).  
5. **Common grid & CRS** — **UTM 11N (e.g. EPSG:32611)** for Planet-derived fields and TEMPO warped fields.  
6. **Three tropospheric VCD branches** (same geometry / mask where applicable):  
   - **Operational** — NASA **L2 tropospheric VCD** (plus your QA).  
   - **ATBD** — **Your** tropospheric VCD from **L2** using **ATBD** layer math (e.g. SCD and tropospheric AMF from `support_data`, per User Guide).  
   - **Adjusted** — **Your** tropospheric VCD using **custom** tropospheric AMF (e.g. smoke / elevated profile) but **same SCD** as the ATBD branch if you use the ratio method.  
7. **Column → mass (enhancement)** — for **each** branch: same physical step **after** you define **background** and **Δ column** (and **`f_p` weighting** if that’s your plume recipe): convert **excess tropospheric column** (per pixel) to **kg NO₂**, then sum.  
   - *Compare fairly:* same **`f_p`**, same **background rule**, same **pixel area**; only the **VCD input** differs by branch.

---

## Tiny diagram (copy into PowerPoint as Shapes)

```text
PlanetScope  →  time match to TEMPO  →  smoke mask  →  plume fraction f_p
                                                      (warp to UTM 11N + TEMPO grid)

TEMPO L2  →  warp / QA  ──→  [ Operational VCD | ATBD VCD | Adjusted VCD ]
                                      \___________|__________|___________/
                                                    ↓
                                    same plume recipe (background + f_p × Δcolumn)
                                                    ↓
                                    column → mass (kg) → totals (e.g. tonnes)
```

---

## What to say on one slide (elevator version)

“We anchor smoke geometry with **PlanetScope**, align to **TEMPO** in **UTM 11**, build **plume fraction**, then ask how much **NO₂ mass in the plume** we get under **three different column definitions**—**NASA operational**, **ATBD-consistent**, and **profile-adjusted**—using the **same masking and mass conversion** so the comparison is fair.”

---

## Caveat (honest, one line)

Cases that **only** use a **median in a box** (no `f_p`) are a **different** story; this simple flow is for the **Planet + plume fraction** path.
