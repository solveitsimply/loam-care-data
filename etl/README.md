# ETL scaffolding

These scripts pull **taxonomy and common-name** scaffolding from open sources so hand
curation starts from correct botanical names, and record iNaturalist taxon ids so the care
database and the Loam species-ID classifier stay in lockstep.

**They never produce care guidance.** Trefle's and USDA's watering/growth fields are patchy
and inconsistent; the care substance (moisture bands, light, humidity, notes) is written by
hand — see the repo README's provenance table. These scripts write cross-check artifacts to
`etl/out/` (git-ignored); nothing here runs in CI.

| Script | Source | License | Produces |
| --- | --- | --- | --- |
| `fetch_trefle.py` | [treflehq/dump](https://github.com/treflehq/dump) | ODbL-1.0 | `out/trefle-names.csv` — accepted Latin names + common names for cross-check |
| `fetch_usda.py` | [USDA PLANTS](https://plants.usda.gov) | Public domain | `out/usda-names.csv` — symbol, Latin name, common name, native status |
| `enrich_inat.py` | [iNaturalist API](https://api.inaturalist.org) | data CC0/varies | fills `inatTaxonId` on the curated source rows by Latin-name lookup |

## Usage

```sh
python3 etl/fetch_trefle.py --dump path/to/trefle-dump.csv   # or --download
python3 etl/fetch_usda.py --input path/to/usda-plants.txt
python3 etl/enrich_inat.py --write   # queries the iNat API; --write updates data/**/*.json
```

All three are standard-library only and safe to run offline against a pre-downloaded dump
(the fetchers take a local `--dump`/`--input` path; only `enrich_inat.py` and the optional
`--download` reach the network).
