#!/usr/bin/env python3
"""Extract taxonomy + common names + native status from a USDA PLANTS export (public domain).

USDA PLANTS is a U.S. Government work and in the public domain — free to use and redistribute
with attribution as a courtesy. Used only for taxonomy / native-range cross-checks; USDA is
thin on tropical houseplants and never supplies Loam's care guidance.

Download the "Complete PLANTS Checklist" (CSV) from https://plants.usda.gov/csvdownload,
then:

    python3 etl/fetch_usda.py --input ~/Downloads/PLANTS_Checklist.csv

Output: etl/out/usda-names.csv  (symbol, scientific_name, common_name, family)
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out" / "usda-names.csv"

SYMBOL_KEYS = ("symbol", "accepted symbol")
SCI_KEYS = ("scientific name", "scientific name with author", "scientific_name")
COMMON_KEYS = ("common name", "national common name", "common_name")
FAMILY_KEYS = ("family",)


def pick(header, keys):
    lowered = [h.strip().lower() for h in header]
    for key in keys:
        if key in lowered:
            return lowered.index(key)
    return None


def strip_author(name: str) -> str:
    """USDA scientific names carry an author suffix; keep the binomial/trinomial only."""
    parts = name.split()
    kept = []
    for i, tok in enumerate(parts):
        # Author starts at the first Capitalised token after the epithet, or a "(".
        if i >= 2 and (tok[:1].isupper() or tok.startswith("(")):
            break
        kept.append(tok)
    return " ".join(kept) if kept else name


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="USDA PLANTS checklist CSV")
    args = ap.parse_args()
    if not args.input.exists():
        sys.exit(f"no file at {args.input}")

    with args.input.open(newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            sys.exit("empty USDA file")
        sym = pick(header, SYMBOL_KEYS)
        sci = pick(header, SCI_KEYS)
        common = pick(header, COMMON_KEYS)
        fam = pick(header, FAMILY_KEYS)
        if sci is None:
            sys.exit(f"no scientific-name column in {header}")

        out_rows = []
        for row in reader:
            if len(row) <= sci:
                continue
            out_rows.append([
                row[sym].strip() if sym is not None and len(row) > sym else "",
                strip_author(row[sci].strip()),
                row[common].strip() if common is not None and len(row) > common else "",
                row[fam].strip() if fam is not None and len(row) > fam else "",
            ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["symbol", "scientific_name", "common_name", "family"])
        writer.writerows(out_rows)
    print(f"✓ wrote {len(out_rows)} names -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
