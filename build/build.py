#!/usr/bin/env python3
"""Build the shipped Loam care artifacts from the curated source rows.

    data/**/*.json  (rich source rows)
        -> dist/species.json       (the app's vendored envelope; source-only fields stripped)
        -> dist/attributions.json  (drives the app's Data Licenses screen)
        -> dist/taxa-catalog.csv   (id,latinName,category,inatTaxonId — feeds Epic 4)

Python 3 standard library only. Deterministic output (fixed key order, fixed build date)
so the committed dist/ can be diffed and the CI "dist is current" check is stable.
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

import integrity

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
DIST = REPO / "dist"

# Fixed so a rebuild on any day is byte-identical to what is committed.
BUILD_DATE = "2026-07-20"
SCHEMA_VERSION = 2

DATASET_NOTE = (
    "Loam care data v1. Every moisture band, light and humidity preference, toxicity "
    "note, and care note is original Loam curation, written from general horticultural "
    "knowledge and released under ODbL-1.0. Trefle (ODbL) and USDA PLANTS (public "
    "domain) are used only for taxonomy and common-name cross-checks — never as a source "
    "of watering guidance. Compiled openly at github.com/solveitsimply/loam-care-data."
)

# Explicit key order for a shipped row (stable diffs; the app decodes by name).
SHIPPED_ORDER = [
    "id", "latinName", "commonNames", "category", "bandLowPct", "bandHighPct",
    "light", "humidity", "toxicityNote", "careNotes", "provenance",
]
PROV_ORDER = ["source", "sourceRef", "license", "curatedBy", "curatedAt"]

# Source-only fields the build strips before shipping.
SOURCE_ONLY = {"inatTaxonId", "plantingContext"}


def load_source_rows() -> list[dict]:
    rows: list[dict] = []
    files = sorted(DATA.rglob("*.json"))
    if not files:
        sys.exit(f"no source rows found under {DATA.relative_to(REPO)}")
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            sys.exit(f"{path.relative_to(REPO)}: invalid JSON — {e}")
        if not isinstance(data, list):
            sys.exit(f"{path.relative_to(REPO)}: expected a JSON array of rows")
        for row in data:
            row["_sourceFile"] = str(path.relative_to(REPO))
            rows.append(row)
    return rows


def validate_source_only(rows: list[dict]) -> list[str]:
    """Check the two source-only fields (they never ship, but must be well-formed)."""
    errors: list[str] = []
    for row in rows:
        rid = row.get("id", "<unknown>")
        ctx = row.get("plantingContext")
        if ctx not in ("indoor", "outdoor"):
            errors.append(f"{rid}: plantingContext must be 'indoor' or 'outdoor', got {ctx!r}")
        tid = row.get("inatTaxonId", None)
        if tid is not None and not (isinstance(tid, int) and not isinstance(tid, bool)):
            errors.append(f"{rid}: inatTaxonId must be an integer or null, got {tid!r}")
    return errors


def to_shipped(row: dict) -> dict:
    prov = row["provenance"]
    shipped = {k: row[k] for k in SHIPPED_ORDER}
    shipped["provenance"] = {k: prov.get(k) for k in PROV_ORDER}
    return shipped


def build_species(rows: list[dict]) -> dict:
    shipped = [to_shipped(r) for r in rows]
    shipped.sort(key=lambda r: r["id"])
    return {
        "version": SCHEMA_VERSION,
        "generated": BUILD_DATE,
        "note": DATASET_NOTE,
        "species": shipped,
    }


def build_attributions() -> dict:
    return {
        "datasetName": "Loam care data",
        "datasetLicense": "ODbL-1.0",
        "datasetURL": "https://github.com/solveitsimply/loam-care-data",
        "generated": BUILD_DATE,
        "note": (
            "Loam's care database is original curation, published openly under ODbL 1.0. "
            "Trefle and USDA PLANTS are credited for taxonomy and common-name cross-checks; "
            "neither supplies watering guidance."
        ),
        "odblSummary": (
            "In plain English: you're free to share and adapt this data, as long as you "
            "credit Loam, keep any redistributed database open under the same licence, and "
            "note what you changed."
        ),
        "odblURL": "https://opendatacommons.org/licenses/odbl/1-0/",
        "entries": [
            {
                "source": "Loam original curation",
                "license": "ODbL-1.0",
                "url": "https://github.com/solveitsimply/loam-care-data",
                "detail": "Every moisture band, light and humidity preference, toxicity note, and care note.",
            },
            {
                "source": "Trefle",
                "license": "ODbL-1.0",
                "url": "https://trefle.io",
                "detail": "Taxonomy and common-name cross-checks. Never a source of watering guidance.",
            },
            {
                "source": "USDA PLANTS Database",
                "license": "Public domain (U.S. Government work)",
                "url": "https://plants.usda.gov",
                "detail": "Taxonomy and native-range cross-checks.",
            },
        ],
    }


def build_taxa_catalog(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["id", "latinName", "category", "inatTaxonId"])
    for row in sorted(rows, key=lambda r: r["id"]):
        tid = row.get("inatTaxonId")
        writer.writerow([row["id"], row["latinName"], row["category"], "" if tid is None else tid])
    return out.getvalue()


def dump_json(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    rows = load_source_rows()

    # Source-only validation first (fields that never ship).
    src_errors = validate_source_only(rows)

    # Strip the bookkeeping field we attached for error messages.
    for row in rows:
        row.pop("_sourceFile", None)

    envelope = build_species(rows)

    # Gate the shipped rows with the same checks CI and the app use.
    row_errors = integrity.check_rows(envelope["species"])
    attributions = build_attributions()
    text_errors = integrity.check_forbidden_text(
        ("species.json", dump_json(envelope)),
        ("attributions.json", dump_json(attributions)),
    )

    errors = src_errors + row_errors + text_errors
    if errors:
        print(f"✗ build FAILED — {len(errors)} error(s):\n", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    DIST.mkdir(exist_ok=True)
    (DIST / "species.json").write_text(dump_json(envelope), encoding="utf-8")
    (DIST / "attributions.json").write_text(dump_json(attributions), encoding="utf-8")
    (DIST / "taxa-catalog.csv").write_text(build_taxa_catalog(rows), encoding="utf-8")

    known_inat = sum(1 for r in rows if r.get("inatTaxonId") is not None)
    indoor = sum(1 for r in rows if r.get("plantingContext") == "indoor")
    outdoor = sum(1 for r in rows if r.get("plantingContext") == "outdoor")
    print(
        f"✓ built {len(rows)} species "
        f"({indoor} indoor / {outdoor} outdoor, {known_inat} with iNat ids) "
        f"-> dist/species.json, dist/attributions.json, dist/taxa-catalog.csv"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
