# TEMPO NO₂ — flowchart (design)

**Project:** `tempo-no2-vcd-from-scratch`  
**Status:** design only — skeleton for manual PowerPoint (or Mermaid export).

---

## Skeleton — high level only (manual draw)

Use this as the **spine** for your deck. Few boxes; add arrows in PowerPoint.

```text
PlanetScope  →  time ~ TEMPO  →  smoke mask  →  plume fraction f_p
                                                       ↘
TEMPO NO₂ L2 (+ QA)  ─────────────────────────────→  same UTM 11N grid
                                                       ↓
                    ┌──────────────┬──────────────┬──────────────┐
                    │  Operational │   ATBD VCD   │ Adjusted VCD │
                    │     VCD      │              │              │
                    └──────────────┴──────────────┴──────────────┘
                                       ↓
              same column → enhancement mass  (same f_p + background rules)
                                       ↓
                         totals · maps · tables
```

---

## Same skeleton — Mermaid (optional preview)

Paste into [mermaid.live](https://mermaid.live) if you want a quick layout.

```mermaid
flowchart TB
  subgraph P [PlanetScope path]
    PS[PlanetScope imagery]
    TM[Time alignment with TEMPO overpass]
    SM[Smoke mask]
    FP[Plume fraction f_p]
  end

  subgraph T [TEMPO]
    L2[TEMPO NO₂ L2 + QA / screen]
  end

  G[Co-register on common UTM zone 11N grid]

  subgraph V [Three tropospheric VCD branches]
    OP[Operational VCD]
    ATBD[VCD from ATBD layer recipe]
    ADJ[VCD from adjusted AMF / profile]
  end

  M[Column → enhancement mass — same recipe per branch<br/>f_p · Δcolumn rules unchanged]

  OUT[Report: kg / tonnes · figures · tables]

  PS --> TM --> SM --> FP --> G
  L2 --> G
  G --> OP
  G --> ATBD
  G --> ADJ
  OP --> M
  ATBD --> M
  ADJ --> M
  M --> OUT
```



**Note:** `f_p` affects **mass** inside **M** (and usually enters **before** or **inside** your ΔVCD plume definition), not as a separate fourth VCD branch.

---

## Legend (three branches)


| Branch          | Short meaning                                                                    |
| --------------- | -------------------------------------------------------------------------------- |
| **Operational** | NASA L2 tropospheric VCD product field (+ your QA)                               |
| **ATBD**        | Tropospheric VCD you build from L2 `**support_data`** using ATBD-style layer AMF |
| **Adjusted**    | Same slant signal + **your** tropospheric AMF (e.g. smoke / elevated **P_k**)    |


Lock names and equations to **NASA User Guide + ATBD** before coding.

---

## Design checklist (still record before implementation)

1. Operational field path + QA.
2. NASA definition of **slant column** vs tropospheric AMF (pairing valid?).
3. Native L2 vs warped grid for layer sums; **one** reference grid for all three branches + `f_p`.
4. **P_k** / adjusted AMF assumptions + sensitivity.
5. Fair comparison: same `**f_p`**, same **background**, same **mass** conversion when comparing branches.

---

## Appendix — layer-level detail (optional second slide)

Use this **only** if you need the internal ATBD / Adj math on a separate figure. Not part of the high-level skeleton.

```mermaid
flowchart TB
  subgraph ingest [Ingest]
    L2[TEMPO NO2 L2 NetCDF]
    META[User Guide / ATBD field definitions]
  end

  subgraph op [Operational VCD]
    VOP["Tropospheric VCD from NASA product<br/>e.g. vertical_column_troposphere"]
  end

  subgraph atbd [ATBD tropospheric VCD]
    SCD["SCD — NASA field — verify strat/trop meaning"]
    LAY["W_k , S_k from gas_profile , c_k T , geometry"]
    AMF0["AMF_trop,ATBD = Σ W_k S_k c_k"]
    V0["VCD_ATBD = SCD / AMF_trop,ATBD if pairing valid"]
  end

  subgraph adj [Adjusted tropospheric VCD]
    PK["User P_k normalized in troposphere"]
    AMF1["AMF_trop,adj = Σ W_k P_k c_k"]
    V1["VCD_adj = SCD / AMF_trop,adj<br/>or VCD_ATBD × AMF_ATBD / AMF_adj"]
  end

  L2 --> META --> VOP
  L2 --> SCD
  L2 --> LAY
  LAY --> AMF0 --> V0
  LAY --> PK --> AMF1 --> V1
  AMF0 -.-> V1
  V0 -.-> V1
```



---

## Export

- **Mermaid:** [mermaid.live](https://mermaid.live) → SVG/PNG.  
- **PowerPoint starter:** `TEMPO_NO2_VCD_flowchart.pptx` (optional; script: `scripts/build_flowchart_deck.py`).

