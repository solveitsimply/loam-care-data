#!/usr/bin/env python3
"""Integrity gates for the Loam care database.

Mirrors the LoamKit `SpeciesCatalogTests` acceptance checks (PLAN §18) so the same
invariants are enforced here, at the source, and again in the app against the vendored
copy. Python 3 standard library only — no third-party dependencies.

Run standalone to check the built artifacts:

    python3 build/integrity.py

or import `check_shipped` / `check_rows` from the build script.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / "dist"

# --- Frozen contract (matches LoamKit CoreTypes.swift) -----------------------

CATEGORIES = {"succulent", "mediterranean", "tropical", "citrusFruit", "herbVeg", "moistureLover"}

# PlantCategory.defaultBand — the envelope each band must sit inside.
ENVELOPES = {
    "succulent": (15, 20),
    "mediterranean": (15, 25),
    "tropical": (30, 40),
    "citrusFruit": (25, 35),
    "herbVeg": (35, 45),
    "moistureLover": (45, 50),
}

LIGHT_LEVELS = {"low", "medium", "bright", "fullSun"}
HUMIDITY_LEVELS = {"low", "average", "high"}

ALLOWED_SOURCES = {"original", "trefle", "usda"}
ALLOWED_LICENSES = {"ODbL-1.0", "CC0-1.0", "public-domain"}

BAND_FLOOR = 5
BAND_CEIL = 60

ID_RE = re.compile(r"^[a-z0-9-]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Fields that appear in a *shipped* row (source-only fields must be stripped by the build).
SHIPPED_KEYS = {
    "id", "latinName", "commonNames", "category", "bandLowPct", "bandHighPct",
    "light", "humidity", "toxicityNote", "careNotes", "provenance",
}
PROVENANCE_KEYS = {"source", "sourceRef", "license", "curatedBy", "curatedAt"}

# --- Licensing red lines -----------------------------------------------------

# Never allowed anywhere in the shipped artifacts. The first five match the app's
# `testNoForbiddenProvenanceStringsInDataset`; the rest are extra NC/ND safety.
FORBIDDEN_SUBSTRINGS = [
    "pfaf", "perenual", "openfarm", "nc-nd", "cc-by-nc",
    "cc-by-nc-nd", "by-nc", "by-nd", "noncommercial", "noderivatives",
]

# --- Voice red lines (calm, non-alarm, no medical/veterinary claims) ---------

VOICE_BANNED = [
    "safe for", "safe if", "non-toxic and safe", "vet-approved", "vet approved",
    "guaranteed", "deadly", "fatal", "will die", "poison your", "call your vet",
    "call poison", "emergency vet", "life-threatening",
]


def check_rows(rows: list[dict]) -> list[str]:
    """Return a list of human-readable error strings for a list of shipped rows."""
    errors: list[str] = []
    seen_ids: dict[str, int] = {}

    for i, row in enumerate(rows):
        rid = row.get("id", f"<row {i}>")

        # Shape: exactly the shipped keys, nothing leaked from the source rows.
        extra = set(row.keys()) - SHIPPED_KEYS
        missing = SHIPPED_KEYS - set(row.keys())
        if extra:
            errors.append(f"{rid}: unexpected field(s) {sorted(extra)} (source-only fields must be stripped)")
        if missing:
            errors.append(f"{rid}: missing field(s) {sorted(missing)}")
            continue  # further checks would KeyError

        # id
        if not isinstance(rid, str) or not rid:
            errors.append(f"{rid}: empty id")
        elif not ID_RE.match(rid):
            errors.append(f"{rid}: id is not kebab-case (^[a-z0-9-]+$)")
        seen_ids[rid] = seen_ids.get(rid, 0) + 1

        # latinName
        if not isinstance(row["latinName"], str) or not row["latinName"].strip():
            errors.append(f"{rid}: empty latinName")

        # commonNames + alias hygiene
        names = row["commonNames"]
        if not isinstance(names, list) or not names:
            errors.append(f"{rid}: no common names")
        else:
            if any((not isinstance(n, str)) or not n.strip() for n in names):
                errors.append(f"{rid}: a blank common name")
            folded = [_fold(n) for n in names if isinstance(n, str)]
            if len(set(folded)) != len(folded):
                errors.append(f"{rid}: duplicate common-name aliases {names}")

        # careNotes
        if not isinstance(row["careNotes"], str) or not row["careNotes"].strip():
            errors.append(f"{rid}: empty careNotes")

        # Band
        low, high = row["bandLowPct"], row["bandHighPct"]
        if not _is_number(low) or not _is_number(high):
            errors.append(f"{rid}: band values must be numbers")
        else:
            if high <= low:
                errors.append(f"{rid}: band is inverted ({low}-{high})")
            if low < BAND_FLOOR:
                errors.append(f"{rid}: band bottom {low} below plausible floor {BAND_FLOOR}")
            if high > BAND_CEIL:
                errors.append(f"{rid}: band top {high} above plausible ceiling {BAND_CEIL}")

        # Category + envelope containment (stricter than the app's overlap check;
        # inside implies overlap, so the app's gate stays satisfied).
        cat = row["category"]
        if cat not in CATEGORIES:
            errors.append(f"{rid}: unknown category '{cat}'")
        elif _is_number(low) and _is_number(high):
            env_lo, env_hi = ENVELOPES[cat]
            if low < env_lo or high > env_hi:
                errors.append(
                    f"{rid}: band {low}-{high} not inside {cat} envelope {env_lo}-{env_hi}"
                )

        # Light / humidity enums
        if row["light"] not in LIGHT_LEVELS:
            errors.append(f"{rid}: unknown light '{row['light']}'")
        if row["humidity"] not in HUMIDITY_LEVELS:
            errors.append(f"{rid}: unknown humidity '{row['humidity']}'")

        # toxicityNote: may be null; if present must be a non-empty string
        tox = row["toxicityNote"]
        if tox is not None and (not isinstance(tox, str) or not tox.strip()):
            errors.append(f"{rid}: toxicityNote present but blank (use null instead)")

        # Provenance
        prov = row["provenance"]
        if not isinstance(prov, dict):
            errors.append(f"{rid}: provenance missing")
        else:
            if set(prov.keys()) != PROVENANCE_KEYS:
                errors.append(f"{rid}: provenance keys {sorted(prov.keys())} != {sorted(PROVENANCE_KEYS)}")
            else:
                if prov["source"] not in ALLOWED_SOURCES:
                    errors.append(f"{rid}: provenance.source '{prov['source']}' not in {sorted(ALLOWED_SOURCES)}")
                if prov["license"] not in ALLOWED_LICENSES:
                    errors.append(f"{rid}: provenance.license '{prov['license']}' not in {sorted(ALLOWED_LICENSES)}")
                if not isinstance(prov["curatedBy"], str) or not prov["curatedBy"].strip():
                    errors.append(f"{rid}: provenance.curatedBy empty")
                if not isinstance(prov["curatedAt"], str) or not DATE_RE.match(prov["curatedAt"] or ""):
                    errors.append(f"{rid}: provenance.curatedAt not yyyy-mm-dd")

        # Voice: no alarm phrasing / medical claims in the reader-facing text.
        blob = f"{tox or ''} {row['careNotes']}".lower()
        for phrase in VOICE_BANNED:
            if phrase in blob:
                errors.append(f"{rid}: forbidden voice phrase '{phrase}'")

    # Unique ids
    for rid, n in seen_ids.items():
        if n > 1:
            errors.append(f"{rid}: duplicate id appears {n} times")

    return errors


def check_forbidden_text(*texts: str) -> list[str]:
    """Return errors for any forbidden provenance string in the given raw texts."""
    errors: list[str] = []
    for label, text in _pairs(texts):
        hay = text.lower()
        for needle in FORBIDDEN_SUBSTRINGS:
            if needle in hay:
                errors.append(f"{label}: contains forbidden provenance string '{needle}'")
    return errors


def check_shipped() -> list[str]:
    """Load and check the built dist/ artifacts. Returns a list of errors."""
    errors: list[str] = []

    species_path = DIST / "species.json"
    attrib_path = DIST / "attributions.json"
    taxa_path = DIST / "taxa-catalog.csv"

    if not species_path.exists():
        return [f"missing {species_path.relative_to(REPO)} — run `make build` first"]

    species_text = species_path.read_text(encoding="utf-8")
    envelope = json.loads(species_text)

    if envelope.get("version") != 2:
        errors.append(f"species.json version should be 2, got {envelope.get('version')!r}")
    if not DATE_RE.match(envelope.get("generated", "")):
        errors.append("species.json 'generated' not yyyy-mm-dd")
    for key in ("version", "generated", "note", "species"):
        if key not in envelope:
            errors.append(f"species.json missing envelope key '{key}'")

    rows = envelope.get("species", [])
    errors += check_rows(rows)

    # species must be sorted by id (the build sorts; assert it stuck).
    ids = [r.get("id", "") for r in rows]
    if ids != sorted(ids):
        errors.append("species.json is not sorted by id")

    # Forbidden strings across both shipped artifacts.
    attrib_text = attrib_path.read_text(encoding="utf-8") if attrib_path.exists() else ""
    errors += check_forbidden_text(("species.json", species_text), ("attributions.json", attrib_text))
    if not attrib_path.exists():
        errors.append("missing dist/attributions.json")

    # taxa-catalog coverage: every shipped id must appear.
    if taxa_path.exists():
        catalog_ids = set()
        for line in taxa_path.read_text(encoding="utf-8").splitlines()[1:]:
            if line.strip():
                catalog_ids.add(line.split(",", 1)[0])
        missing = set(ids) - catalog_ids
        if missing:
            errors.append(f"taxa-catalog.csv missing {len(missing)} ids, e.g. {sorted(missing)[:5]}")
    else:
        errors.append("missing dist/taxa-catalog.csv")

    return errors


# --- helpers -----------------------------------------------------------------

def _fold(s: str) -> str:
    return " ".join(s.lower().split())


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _pairs(texts):
    it = iter(texts)
    for item in it:
        if isinstance(item, tuple):
            yield item
        else:
            yield (item, next(it))


def main() -> int:
    errors = check_shipped()
    if errors:
        print(f"✗ integrity check FAILED with {len(errors)} error(s):\n", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    envelope = json.loads((DIST / "species.json").read_text(encoding="utf-8"))
    print(f"✓ integrity check passed — {len(envelope['species'])} species, version {envelope['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
