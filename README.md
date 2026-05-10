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

Build or download `google-maps-scraper`, then point LOL Maps to the binary.

In this workspace the binary is already available at:

```bash
../google-maps-scraper/google-maps-scraper
```

No Google API key is required. Email extraction is enabled, so each run also visits business websites to look for public email addresses.

## Seed Existing Web UI Results

If you already ran jobs in the Web UI, seed completed CSVs:

```bash
python3 scripts/loolmaps.py seed-from-web --web-data ../google-maps-scraper/gmapsdata
```

## Run Three CLI Workers

Start three terminals, or run these in the background:

```bash
python3 scripts/loolmaps.py run-worker --index 0 --count 3 --scraper-bin ../google-maps-scraper/google-maps-scraper
python3 scripts/loolmaps.py run-worker --index 1 --count 3 --scraper-bin ../google-maps-scraper/google-maps-scraper
python3 scripts/loolmaps.py run-worker --index 2 --count 3 --scraper-bin ../google-maps-scraper/google-maps-scraper
```

Each worker skips cities that already have a cleaned CSV.

On macOS, use LaunchAgent plists if the workers must keep running after the terminal/chat session ends:

```bash
launchctl bootstrap gui/$(id -u) launch/com.loolmaps.worker0.plist
launchctl bootstrap gui/$(id -u) launch/com.loolmaps.worker1.plist
launchctl bootstrap gui/$(id -u) launch/com.loolmaps.worker2.plist
```

Stop them with:

```bash
launchctl bootout gui/$(id -u) launch/com.loolmaps.worker0.plist
launchctl bootout gui/$(id -u) launch/com.loolmaps.worker1.plist
launchctl bootout gui/$(id -u) launch/com.loolmaps.worker2.plist
```

## Refresh Outputs

```bash
python3 scripts/loolmaps.py export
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
python3 scripts/loolmaps.py status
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
