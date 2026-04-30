"""CLI: build run_summary.csv from existing mass_summary_*.json files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tempo_no2_scratch.summary_csv import rebuild_run_summary_csv


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Write run_summary.csv next to existing mass_summary_*.json (no L2 reprocess).",
    )
    ap.add_argument(
        "path",
        type=Path,
        help="Run folder (…/runs/<granule>) or …/04_mass directory",
    )
    args = ap.parse_args(argv)
    out = rebuild_run_summary_csv(args.path)
    if out is None:
        print("No mass_summary_*.json found under:", args.path.resolve(), file=sys.stderr)
        return 1
    print("Wrote:")
    print(" ", out[0])
    print(" ", out[1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
