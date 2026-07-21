# Source-row schema

Each file under `data/houseplants/` and `data/outdoor/` is a JSON array of **source rows**.
`build/build.py` concatenates every array, validates it, strips the two source-only fields,
and emits the shipped `dist/species.json` in the app's vendored envelope.

## A source row

```json
{
  "id": "monstera-deliciosa",
  "latinName": "Monstera deliciosa",
  "commonNames": ["Monstera", "Swiss cheese plant"],
  "category": "tropical",
  "bandLowPct": 30,
  "bandHighPct": 40,
  "light": "bright",
  "humidity": "average",
  "toxicityNote": "Contains calcium oxalates — best kept out of reach of curious pets and children.",
  "careNotes": "Let the top inch or two of mix dry before watering...",
  "inatTaxonId": 128504,
  "plantingContext": "indoor",
  "provenance": {
    "source": "original",
    "sourceRef": null,
    "license": "ODbL-1.0",
    "curatedBy": "Loam",
    "curatedAt": "2026-07-20"
  }
}
```

### Fields

| Field | Ships? | Notes |
| --- | --- | --- |
| `id` | yes | Stable kebab-case key `^[a-z0-9-]+$`. **Append-only** — never rename or reuse; user plants reference it. |
| `latinName` | yes | Botanical name. |
| `commonNames` | yes | Vernacular names, display name first, rest are search aliases. **Do not put a full Latin binomial here** (it lives in `latinName`); binomials in `commonNames` skew search ranking. |
| `category` | yes | One of: `succulent`, `mediterranean`, `tropical`, `citrusFruit`, `herbVeg`, `moistureLover`. |
| `bandLowPct` / `bandHighPct` | yes | Starting "water when below" band, in WH51 relative-% units. Must sit **inside** the category envelope (below) and satisfy `5 ≤ low < high ≤ 60`. |
| `light` | yes | One of: `low`, `medium`, `bright`, `fullSun`. |
| `humidity` | yes | One of: `low`, `average`, `high`. |
| `toxicityNote` | yes | Neutral, factual, or `null` when we are not confident. No alarm phrasing; no "safe for" reassurance. |
| `careNotes` | yes | One or two calm, practical sentences. No medical/veterinary claims, no guarantees. |
| `provenance` | yes | `source` ∈ {`original`, `trefle`, `usda`}; `license` ∈ {`ODbL-1.0`, `CC0-1.0`, `public-domain`}; `curatedBy`; `curatedAt` (`yyyy-mm-dd`). Care rows are `original`/`ODbL-1.0`. |
| `inatTaxonId` | **no** | iNaturalist taxon id where known (integer) or `null`. Stripped by the build; feeds the Epic 4 classifier-parity gate via `dist/taxa-catalog.csv`. |
| `plantingContext` | **no** | `indoor` or `outdoor`. Stripped by the build; used to keep the ~170 house / ~130 garden balance honest. |

## Category moisture envelopes

Bands must sit inside their category's envelope (these match `PlantCategory.defaultBand` in
LoamKit; the integrity gate asserts overlap, and curation keeps rows inside):

| Category | Envelope (low–high %) |
| --- | --- |
| `succulent` | 15–20 |
| `mediterranean` | 15–25 |
| `tropical` | 30–40 |
| `citrusFruit` | 25–35 |
| `herbVeg` | 35–45 |
| `moistureLover` | 45–50 |

## The shipped envelope (`dist/species.json`)

```json
{
  "version": 2,
  "generated": "2026-07-20",
  "note": "Loam care data v1 ...",
  "species": [ { "id": "...", "...": "...", "bandLowPct": 30, "bandHighPct": 40, "...": "..." } ]
}
```

`species` is sorted by `id`. Each entry is a source row minus `inatTaxonId` and
`plantingContext`. The app decodes this file directly (`LoamKit/Species/SpeciesProfile.swift`).
