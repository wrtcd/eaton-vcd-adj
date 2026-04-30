"""Build TEMPO NO2 VCD flowchart PowerPoint. Run: py -3 scripts/build_flowchart_deck.py"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]

# Widescreen 16:9
W = Inches(13.333)
H = Inches(7.5)

# Colors (RGB)
C_INGEST = RGBColor(0xE8, 0xE8, 0xEE)
C_OP = RGBColor(0xC8, 0xE6, 0xC9)
C_ATBD = RGBColor(0xBB, 0xDE, 0xFB)
C_ADJ = RGBColor(0xFF, 0xE0, 0xB2)
C_OUT = RGBColor(0xE1, 0xBE, 0xE7)


def _box(slide, left, top, width, height, text: str, fill: RGBColor | None = None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = RGBColor(0x33, 0x33, 0x33)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0.08)
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(12)
    p.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
    p.alignment = PP_ALIGN.CENTER
    return shp


def _title_bar(slide, text: str):
    tb = slide.shapes.add_textbox(Inches(0.4), Inches(0.25), Inches(12.5), Inches(0.55))
    p = tb.text_frame.paragraphs[0]
    p.text = text
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)


    slide = prs.slides.add_slide(prs.slide_layouts[6])
    tb = slide.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.5), Inches(1.5))
    p = tb.text_frame.paragraphs[0]
    p.text = "TEMPO NO₂ — three VCD pathways"
    p.font.size = Pt(40)
    p.font.bold = True
    p2 = tb.text_frame.add_paragraph()
    p2.text = "Operational · ATBD-constructed · Adjusted (custom profile AMF)"
    p2.font.size = Pt(20)
    p2.space_before = Pt(12)
    p3 = tb.text_frame.add_paragraph()
    p3.text = "tempo-no2-vcd-from-scratch — design flowchart"
    p3.font.size = Pt(14)
    p3.font.italic = True
    p3.space_before = Pt(24)


def slide_legend_and_checklist(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _title_bar(slide, "Legend and design checklist (edit as you lock NASA docs)")

    rows = [
        ("Operational", "NASA L2 product field(s) + your QA / screening"),
        ("ATBD", "Recomputed from support_data + ATBD equations"),
        ("Adjusted (Adj)", "Same layer math; prior shape S_k → your shape P_k in AMF sum"),
    ]
    table = slide.shapes.add_table(4, 2, Inches(0.5), Inches(1.0), Inches(12.3), Inches(2.0)).table
    table.cell(0, 0).text = "Pathway"
    table.cell(0, 1).text = "Meaning"
    for i, (a, b) in enumerate(rows, start=1):
        table.cell(i, 0).text = a
        table.cell(i, 1).text = b
    for r in range(4):
        for c in range(2):
            for p in table.cell(r, c).text_frame.paragraphs:
                p.font.size = Pt(11)

    bx = slide.shapes.add_textbox(Inches(0.5), Inches(3.2), Inches(12.3), Inches(3.8))
    tf = bx.text_frame
    tf.word_wrap = True
    items = [
        "Before coding: confirm operational variable path and QA flags.",
        "Verify NASA definition of slant column used with tropospheric AMF (User Guide).",
        "Decide native L2 grid vs common warped grid for layer sums.",
        "Specify P_k parameterization (smoke / elevated layer) + sensitivity plan.",
        "Same QA mask for fair Op vs ATBD vs Adj, or document if not.",
    ]
    for i, line in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = f"• {line}"
        p.font.size = Pt(14)
        p.space_after = Pt(6)


def slide_main_flowchart(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _title_bar(slide, "Processing flow (arrange connectors freely in PowerPoint)")

    y0 = Inches(1.05)
    # --- Ingest (left column) ---
    _box(slide, Inches(0.35), y0, Inches(2.35), Inches(0.75), "TEMPO NO₂\nL2 NetCDF granule", C_INGEST)
    _box(
        slide,
        Inches(0.35),
        Inches(1.95),
        Inches(2.35),
        Inches(0.85),
        "Lock field meanings\n(User Guide + ATBD)",
        C_INGEST,
    )

    # --- Operational (column 2) ---
    _box(
        slide,
        Inches(3.15),
        Inches(1.35),
        Inches(2.85),
        Inches(1.55),
        "Operational\ntropospheric VCD\n\nNASA product field\n(e.g. vertical_column_troposphere)\n+ QA / mask",
        C_OP,
    )

    # --- ATBD path (column 3) ---
    x_at = Inches(6.45)
    _box(
        slide,
        x_at,
        y0,
        Inches(3.05),
        Inches(0.62),
        "SCD (slant column)\n— NASA field + strat/trop meaning",
        C_ATBD,
    )
    _box(
        slide,
        x_at,
        Inches(1.82),
        Inches(3.05),
        Inches(0.95),
        "Layer inputs (L2 support_data):\nW_k , gas_profile→S_k , T_k→c_k\nsurface & tropopause, η layers",
        C_ATBD,
    )
    _box(
        slide,
        x_at,
        Inches(2.92),
        Inches(3.05),
        Inches(0.62),
        "AMF_trop,ATBD = Σ W_k S_k c_k\n(troposphere only)",
        C_ATBD,
    )
    _box(
        slide,
        x_at,
        Inches(3.67),
        Inches(3.05),
        Inches(0.62),
        "VCD_ATBD = SCD / AMF_trop,ATBD\n(if pairing valid per NASA)",
        C_ATBD,
    )

    # --- Adjusted path (column 4) ---
    x_adj = Inches(9.85)
    _box(
        slide,
        x_adj,
        y0,
        Inches(2.85),
        Inches(0.75),
        "User profile P_k\n(normalized in troposphere;\nreplaces S_k in sum)",
        C_ADJ,
    )
    _box(
        slide,
        x_adj,
        Inches(1.9),
        Inches(2.85),
        Inches(0.62),
        "AMF_trop,adj = Σ W_k P_k c_k",
        C_ADJ,
    )
    _box(
        slide,
        x_adj,
        Inches(2.65),
        Inches(2.85),
        Inches(0.95),
        "VCD_adj = SCD / AMF_trop,adj\n\nor VCD_ATBD × (AMF_ATBD / AMF_adj)",
        C_ADJ,
    )

    # --- Outputs ---
    _box(
        slide,
        Inches(3.8),
        Inches(5.35),
        Inches(6.0),
        Inches(0.75),
        "Outputs: optional warp to common grid · masks · maps · tables",
        C_OUT,
    )

    # Small hint text
    hint = slide.shapes.add_textbox(Inches(0.35), Inches(6.25), Inches(12.6), Inches(0.9))
    hp = hint.text_frame.paragraphs[0]
    hp.text = (
        "Tip: Use Insert → Shapes → Elbow Arrow to connect boxes. "
        "Duplicate this slide to iterate (e.g. add stratospheric separation box once defined in User Guide)."
    )
    hp.font.size = Pt(11)
    hp.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def main() -> None:
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    slide_title(prs)
    slide_legend_and_checklist(prs)
    slide_main_flowchart(prs)
    out = ROOT / "TEMPO_NO2_VCD_flowchart.pptx"
    prs.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
