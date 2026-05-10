# LOL Maps

LOL Maps is a local lead-collection workflow for Google Maps hospital and clinic listings. It wraps the open-source `gosom/google-maps-scraper` binary and runs city-specific CLI jobs in parallel without Docker.

## What It Collects

The cleaned CSV and Excel outputs include:

- `state`
- `city`
- `search_keywords`
- `google_maps_url`
- `business_name`
- `category`
- `address`
- `website`
- `phone`
- `emails`
- `avg_review`
- `review_count`
- `latitude`
- `longitude`
- `place_id`
- `cid`
- `source_file`

Rows are sorted by `review_count` descending, then `avg_review` descending.

## Setup

The easiest setup is the shell helper:

```bash
./scripts/setup.sh install
```

That clones and builds `google-maps-scraper` into `.deps/` if a scraper binary is not already configured.

If you already have a scraper binary, pass it with `SCRAPER_BIN`:

```bash
SCRAPER_BIN=/path/to/google-maps-scraper ./scripts/setup.sh start
```

In this workspace the binary is already available at:

```bash
../google-maps-scraper/google-maps-scraper
```

No Google API key is required. Email extraction is enabled, so each run also visits business websites to look for public email addresses.

## Seed Existing Web UI Results

If you already ran jobs in the Web UI, seed completed CSVs:

```bash
WEB_DATA=../google-maps-scraper/gmapsdata ./scripts/setup.sh seed
```

## Run Three CLI Workers

Start three macOS LaunchAgent workers:

```bash
SCRAPER_BIN=../google-maps-scraper/google-maps-scraper ./scripts/setup.sh start
```

Each worker skips cities that already have a cleaned CSV.

Stop them with:

```bash
./scripts/setup.sh stop
```

Check progress:

```bash
./scripts/setup.sh status
./scripts/setup.sh logs
```

For a fresh local setup that installs, seeds old Web UI data, and starts workers:

```bash
WEB_DATA=../google-maps-scraper/gmapsdata ./scripts/setup.sh all
```

## Refresh Outputs

```bash
./scripts/setup.sh export
```

Outputs:

```text
data/raw/{state}/{city}.csv
data/clean/{state}/{city}.csv
exports/city_manifest.csv
exports/hospital_clinic_leads_master.csv
exports/hospital_clinic_leads_master.xlsx
```

## Check Status

```bash
./scripts/setup.sh status
```

## Concurrency Guidance

Three workers is a practical default without proxies. More workers may be faster, but Google Maps may throttle, show captchas, return empty results, or fail jobs. If you add residential proxies, you can test higher worker counts.

## GitHub Setup

```bash
git init
git add README.md .gitignore scripts/loolmaps.py
git commit -m "first commit"
git branch -M main
git remote add origin git@github.com:ayushganvir/loolmaps.git
git push -u origin main
```
