#!/usr/bin/env python3
"""Extract taxonomy + common names from a Trefle data dump (ODbL 1.0) for cross-checks.

Trefle is ODbL-licensed; this repo redistributing names derived from it is covered by the
repo's own ODbL license + attribution (see ../README.md). **Watering/growth fields are
deliberately ignored** — Trefle never supplies Loam's care guidance.

Input: a Trefle dump CSV (from https://github.com/treflehq/dump). Column names vary between
dump versions, so we match by header heuristics rather than fixed positions.

    python3 etl/fetch_trefle.py --dump ~/Downloads/trefle-species.csv
    python3 etl/fetch_trefle.py --download   # best-effort fetch of the dump repo's CSV

Output: etl/out/trefle-names.csv  (scientific_name, common_name)
"""

from __future__ import annotations

import argparse
import csv
import sys
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out" / "trefle-names.csv"

# Header-name heuristics — first matching column wins.
SCI_KEYS = ("scientific_name", "scientific name", "canonical_name", "name")
COMMON_KEYS = ("common_name", "common name", "vernacular", "common_names")

# The dump repo hosts CSV/JSON exports; point --download at the raw species CSV.
DUMP_URL = "https://raw.githubusercontent.com/treflehq/dump/master/species.csv"

# Care/growth columns we explicitly refuse to carry over, as a guard against anyone
# later "enriching" the care DB from Trefle. Kept for documentation + an assertion.
FORBIDDEN_CARE_COLUMNS = (
    "watering", "moisture", "atmospheric_humidity", "minimum_precipitation",
    "maximum_precipitation", "soil_humidity", "growth",
)


def pick(header: list[str], keys) -> int | None:
    lowered = [h.strip().lower() for h in header]
    for key in keys:
        if key in lowered:
            return lowered.index(key)
    return None


def extract(dump_path: Path) -> list[tuple[str, str]]:
    with dump_path.open(newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            sys.exit(f"{dump_path}: empty dump")
        sci = pick(header, SCI_KEYS)
        common = pick(header, COMMON_KEYS)
        if sci is None:
            sys.exit(f"{dump_path}: no scientific-name column found in {header}")
        rows = []
        for row in reader:
            if len(row) <= sci:
                continue
            name = row[sci].strip()
            cn = row[common].strip() if (common is not None and len(row) > common) else ""
            if name:
                rows.append((name, cn))
    print(f"note: care/growth columns are ignored by design ({', '.join(FORBIDDEN_CARE_COLUMNS)})")
    return rows


def download(dest: Path) -> None:
    print(f"downloading {DUMP_URL} …")
    with urllib.request.urlopen(DUMP_URL, timeout=60) as resp:  # noqa: S310 (trusted host)
        dest.write_bytes(resp.read())
    print(f"saved {dest}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dump", type=Path, help="path to a local Trefle dump CSV")
    ap.add_argument("--download", action="store_true", help="fetch the dump CSV first")
    args = ap.parse_args()

    dump_path = args.dump or (OUT.parent / "trefle-species.csv")
    if args.download:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        download(dump_path)
    if not dump_path.exists():
        sys.exit(f"no dump at {dump_path} — pass --dump PATH or --download")

    rows = extract(dump_path)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["scientific_name", "common_name"])
        writer.writerows(rows)
    print(f"✓ wrote {len(rows)} names -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
