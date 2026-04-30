"""
Split column_to_mass_icon_v3_cylinder.png into:
  - column_to_mass_part_column.png   (cylinder only, no arrow)
  - column_to_mass_part_kg_square.png (platform + weight + rays; no arrow)

Requires: numpy, pillow, scipy
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SRC = ROOT / "assets" / "column_to_mass_icon_v3_cylinder.png"

# Geometry tuned for the v3 asset (1536x1024)
COL_X_MAX = 488       # drop connector/arrow to the right of the cylinder
RIGHT_X_MIN = 592     # start after horizontal leg + bend of arrow (valley in ink histogram)
PAD = 24
DILATE_ITERS = 130
SEED_LUM_MAX = 226
SEED_SAT_MIN = 10


def rgba_with_alpha(rgb: np.ndarray) -> np.ndarray:
    """Opaque where icon ink + dilated fill; transparent elsewhere."""
    r = rgb[:, :, 0].astype(np.float32)
    g = rgb[:, :, 1].astype(np.float32)
    b = rgb[:, :, 2].astype(np.float32)
    lum = (r + g + b) / 3.0
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    seed = (lum < SEED_LUM_MAX) | (sat > SEED_SAT_MIN)
    d = seed.copy().astype(bool)
    for _ in range(DILATE_ITERS):
        d = binary_dilation(d)
    out = np.zeros((*rgb.shape[:2], 4), dtype=np.uint8)
    out[:, :, :3] = rgb.astype(np.uint8)
    out[:, :, 3] = np.where(d, 255, 0).astype(np.uint8)
    return out


def trim_bbox(a: np.ndarray, alpha_min: int = 8) -> tuple[int, int, int, int]:
    m = a[:, :, 3] > alpha_min
    if not m.any():
        return 0, a.shape[0], 0, a.shape[1]
    ys, xs = np.where(m)
    return int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1


def crop_pad(
    rgba: np.ndarray,
    r0: int,
    r1: int,
    c0: int,
    c1: int,
    pad: int,
) -> np.ndarray:
    h, w = rgba.shape[:2]
    r0 = max(0, r0 - pad)
    r1 = min(h, r1 + pad)
    c0 = max(0, c0 - pad)
    c1 = min(w, c1 + pad)
    return rgba[r0:r1, c0:c1].copy()


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    if not src.is_file():
        print(f"ERROR: missing {src}", file=sys.stderr)
        return 1

    rgb = np.asarray(Image.open(src).convert("RGB"))
    rgba = rgba_with_alpha(rgb)
    h, w = rgba.shape[:2]

    # Left: column only (drop connector/arrow to the right)
    left = rgba.copy()
    left[:, COL_X_MAX:, 3] = 0
    r0, r1, c0, c1 = trim_bbox(left)
    left_c = crop_pad(left, r0, r1, c0, c1, PAD)

    # Right: platform + weight (drop arrow from the left)
    right = rgba.copy()
    right[:, :RIGHT_X_MIN, 3] = 0
    r0, r1, c0, c1 = trim_bbox(right)
    right_c = crop_pad(right, r0, r1, c0, c1, PAD)

    out_dir = ROOT / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    p1 = out_dir / "column_to_mass_part_column.png"
    p2 = out_dir / "column_to_mass_part_kg_square.png"
    Image.fromarray(left_c, "RGBA").save(p1, compress_level=6)
    Image.fromarray(right_c, "RGBA").save(p2, compress_level=6)
    print(f"Wrote {p1} ({left_c.shape[1]}x{left_c.shape[0]})")
    print(f"Wrote {p2} ({right_c.shape[1]}x{right_c.shape[0]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
