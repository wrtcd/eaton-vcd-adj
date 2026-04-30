# tempo-no2-vcd-from-scratch

Fresh TEMPO NO₂ project: **operational VCD**, **ATBD-constructed VCD**, and **adjusted (custom-profile AMF) VCD**.

**Current step:** design only.

## PowerPoint flowchart

- Editable deck: `**TEMPO_NO2_VCD_flowchart.pptx`** (regenerate with `py -3 scripts/build_flowchart_deck.py` after `pip install python-pptx`).
- Vector/source of truth for flow logic: `[docs/FLOWCHART.md](docs/FLOWCHART.md)`
- **Simple Planet→plume→3 VCD→mass story:** `[docs/FLOW_SIMPLE.md](docs/FLOW_SIMPLE.md)`

## Three branches → mass (kg)

- Spec: [`docs/THREE_BRANCH_MASS.md`](docs/THREE_BRANCH_MASS.md)  
- Code skeleton: `src/tempo_no2_scratch/` — `mass_kg.py` (shared column→kg), `branches.py` (VCD stubs).  

```bat
py -3 -m pip install -e .
```

Wire stubs to L2 + ATBD + your adjusted AMF; cite NASA User Guide in `docs/`.

---

## Cursor / usage (informal)

**“Context used” (e.g. ~87%):** share of this chat’s **context window** that is full. When it gets high, the system may **summarize or drop** older turns—tell the model anything critical again, or **start a new chat** and point it at this repo + `docs/THREE_BRANCH_MASS.md`.

**“Tickets” / plan limits:** naming depends on your **Cursor plan** (e.g. fast requests, model quota). If something **expires**, it usually **resets** on your billing cycle or you need to **upgrade / enable** usage in account settings—check **cursor.com** or in-app **Settings → Account** for the exact term your UI uses.