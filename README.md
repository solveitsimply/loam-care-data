# Loam Care Data

The open, hand-curated plant-care database behind the [Loam](https://solveitsimply.com/loam)
iOS app — starting soil-moisture bands, light and humidity preferences, neutral toxicity
notes, and calm care guidance for ~300 common houseplants and dry/Mediterranean-climate
garden staples.

**License: [Open Database License (ODbL) 1.0](LICENSE).** You are free to share, adapt, and
build on this database, as long as you **attribute** it, keep any redistributed database
**open under ODbL**, and **note what you changed**.

## What this repo is (and why it is public)

Loam's care database is compiled here, in the open, under ODbL. Two things make that a
deliberate licensing choice rather than an afterthought:

1. **Trefle share-alike.** Loam uses [Trefle](https://trefle.io) — an ODbL-licensed open
   botanical database — for taxonomy and common-name scaffolding. ODbL's share-alike term
   means that if we publicly use an *adapted* database derived from it, we must offer that
   adapted database under ODbL too. **This repository is that adapted database.** Publishing
   it openly under ODbL, with attribution, satisfies share-alike.
2. **The app is a Produced Work.** The proprietary Loam iOS app bundles a *build* of this
   database (`species.json`) and links back here plus to the license from its
   Settings → About → Data Licenses screen. Under ODbL a "Produced Work" — something
   produced *from* the database — may carry its own terms; only the database itself must stay
   open. So the app code can remain closed while this data stays free.

If you only want the data, grab [`dist/species.json`](dist/species.json). If you want to
know where every field came from, read on.

## Sources and provenance

Every care row carries a `provenance` block. The division of labour is strict:

| Source | License | Role | Supplies care guidance? |
| --- | --- | --- | --- |
| **Loam original curation** | ODbL-1.0 | Every moisture band, light/humidity preference, toxicity note, and care note — written by us from general horticultural knowledge and primary references. **This is the product.** | **Yes — all of it.** |
| **[Trefle](https://trefle.io)** ([dumps](https://github.com/treflehq/dump)) | ODbL-1.0 | Taxonomy and common-name cross-checks only. | **Never.** |
| **[USDA PLANTS](https://plants.usda.gov)** | Public domain (U.S. Government work) | Taxonomy and native-range cross-checks only. | **Never.** |

**Trefle and USDA never supply watering guidance.** Their growth/moisture fields are patchy
and inconsistent per species; treating them as the source of care advice would be both
inaccurate and a provenance mess. They are scaffolding for *names and taxonomy*. The care
substance — the thing a Loam user actually reads and waters by — is 100% original Loam work,
released here under ODbL.

### Red lines (never in this dataset, ever)

These are hard exclusions, enforced by [`build/integrity.py`](build/integrity.py) and CI:

- **No [PFAF](https://pfaf.org)** — CC BY-**NC**-**ND** (non-commercial *and* no-derivatives).
- **No [Perenual](https://perenual.com)** — commercial terms that would taint redistribution.
- **No OpenFarm** — service defunct since April 2025; not a planned source.
- **No `NC` (non-commercial) or `ND` (no-derivatives) licensed data or strings** — anywhere.

CI fails if any of `pfaf`, `perenual`, `openfarm`, `nc-nd`, or `cc-by-nc` appears anywhere in
the built artifacts. The app mirrors this same check against the vendored copy.

## Repository layout

```
data/
  houseplants/*.json    # rich source rows — indoor species, grouped by theme
  outdoor/*.json        # rich source rows — garden/landscape species, grouped by theme
  SCHEMA.md             # the source-row shape and how it maps to the shipped envelope
etl/
  fetch_trefle.py       # scaffolding: pull taxonomy + common names from treflehq/dump
  fetch_usda.py         # scaffolding: USDA PLANTS taxonomy/native-range cross-check
  enrich_inat.py        # scaffolding: look up iNaturalist taxon ids by Latin name
build/
  build.py              # source rows -> dist/species.json + dist/attributions.json
  integrity.py          # the integrity gates (shared by build and CI)
dist/
  species.json          # built, vendored into the Loam app verbatim
  attributions.json     # built, drives the app's Data Licenses screen
  taxa-catalog.csv      # id,latinName,category,inatTaxonId — feeds the Epic 4 classifier
.github/workflows/ci.yml
Makefile
```

Source rows carry two extra fields that **do not ship** in `species.json`: `inatTaxonId`
(recorded where known, so the Loam species-ID classifier and the care DB stay in lockstep —
the classifier never outputs a species this database lacks) and `plantingContext`
(`indoor` / `outdoor`, used to keep the house/garden balance honest). The build strips both.

## Building

No third-party dependencies — Python 3 standard library only.

```sh
make build     # writes dist/species.json, dist/attributions.json, dist/taxa-catalog.csv
make check     # runs the integrity gates against the built artifacts
make           # build + check
```

CI runs `make build` and `make check` on every push and pull request, and additionally
verifies that the committed `dist/` matches a fresh build (so a source edit that forgets to
rebuild fails the check).

## Voice

Care copy follows the Loam house voice: calm, practical, never guilt-tripping or alarmist,
and **no medical or veterinary claims**. Toxicity notes are neutral and factual
("contains calcium oxalates — best kept out of reach of curious pets and children"), never
"safe for" reassurances or scare phrasing. The build's voice gate rejects the obvious
offenders; a human verify pass catches the rest.

## Contributing

Corrections to care guidance are welcome — open a PR editing the relevant `data/**/*.json`
row and run `make` before pushing. Please keep the provenance block honest: if you wrote the
guidance yourself, it is `original` curation under ODbL-1.0. Do not paste care text from
any source whose license is not compatible with ODbL redistribution (see the red lines
above).
