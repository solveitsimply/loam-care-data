#!/usr/bin/env python3
"""Fill `inatTaxonId` on curated source rows by looking names up in the iNaturalist API.

iNat taxon ids let the Loam species-ID classifier (Epic 4) and this care database stay in
lockstep — the classifier never outputs a species the care DB lacks (PLAN §17). The ids are
source-only: the build strips them from `species.json` and emits them in `dist/taxa-catalog.csv`.

    python3 etl/enrich_inat.py            # dry run: report matches, write nothing
    python3 etl/enrich_inat.py --write    # update data/**/*.json in place
    python3 etl/enrich_inat.py --all      # re-resolve even rows that already have an id

Polite ~1 req/s against the public API (no key needed). Network-only step; safe to skip —
partial coverage is fine.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
API = "https://api.inaturalist.org/v1/taxa"


def query(latin: str) -> int | None:
    url = f"{API}?" + urllib.parse.urlencode({"q": latin, "per_page": 5, "order": "desc", "order_by": "observations_count"})
    req = urllib.request.Request(url, headers={"User-Agent": "loam-care-data/1.0 (+github.com/solveitsimply/loam-care-data)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (trusted host)
            payload = json.load(resp)
    except Exception as e:  # noqa: BLE001 — scaffolding: report and move on
        print(f"  ! {latin}: {e}")
        return None
    results = payload.get("results", [])
    want = latin.strip().lower()
    for r in results:  # exact Latin-name match only — a wrong genus-level id is worse than null
        if (r.get("name") or "").strip().lower() == want:
            return r.get("id")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="update source files in place")
    ap.add_argument("--all", action="store_true", help="re-resolve rows that already have an id")
    args = ap.parse_args()

    files = sorted(DATA.rglob("*.json"))
    resolved = updated = 0
    for path in files:
        rows = json.loads(path.read_text(encoding="utf-8"))
        dirty = False
        for row in rows:
            if row.get("inatTaxonId") is not None and not args.all:
                continue
            tid = query(row["latinName"])
            time.sleep(1.0)
            if tid is None:
                print(f"  ? {row['id']}: no iNat match for {row['latinName']!r}")
                continue
            resolved += 1
            print(f"  ✓ {row['id']}: {row['latinName']} -> {tid}")
            if row.get("inatTaxonId") != tid:
                row["inatTaxonId"] = tid
                dirty = True
                updated += 1
        if dirty and args.write:
            path.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\nresolved {resolved} ids ({updated} changed){'' if args.write else ' — dry run, nothing written'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
