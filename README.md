# solv-scraper

Python scraper for Swiss orienteering (SOLV) results from the public [Swiss Orienteering Gateway API](https://gateway.swiss-orienteering.ch/v3/api-docs). Downloads per-event JSON result lists, merges them into a unified dataset, and extracts top-10 results for OLG St.Gallen/Appenzell (OLGSGA).

A static **Resultatspiegel** dashboard (`index.html`) lets club members browse merged results in the browser (year filter, search, OLGSGA / top-10 filters).

## Overview

![Resultatspiegel dashboard — stats, filters, and event results for OLGSGA](docs/screenshots/dashboard-resultatspiegel.png)

The dashboard reads merged CSVs from `aggregated-data/` (year selector, OLGSGA / podium / top-10 filters, searchable event list).

## Setup

```bash
pip install -e ".[dev]"
```

## Usage

Run the full pipeline (download + merge + filter + Affinity export):

```bash
python -m solv_scraper --year 2026
```

This downloads all **race** fixtures for **2026 and 2025** that have published results and are not yet in `downloaded-data/`, then writes:

| Output | Description |
|--------|-------------|
| `downloaded-data/YYYY-MM-DD-event-name.json` | Raw Gateway result list (`default` lists) |
| `downloaded-data/YYYY-MM-DD-event-name-<list-type>.json` | Extra published lists such as `final`, `stage-1`, `aggregate`, `side_event`, `supplement` |
| `downloaded-data/*.meta.json` | Event metadata (fixture id, list type, name, map location) |
| `aggregated-data/master-<year>.csv` | All results for that year in a flat schema |
| `aggregated-data/master-top-ten.csv` | Ranks 1–10 for OLGSGA club (all years) |
| `aggregated-data/master-affinity.txt` | OLGSGA top-10 from the last 4 months, grouped by event for Affinity copy-paste |

Listing uses `GET /api/v1/public/activities/fixtures` with `fixture_type=race`, `only_with=result_list`, and `year`. Each selected list is fetched from `GET /api/v1/public/activities/result-lists/{uuid}`. The API is public (no login) and rate-limited to 60 requests per minute; the client paces requests and retries on HTTP 429.

Download skips a list when the matching `.json` already exists. School `fixture_type=scool` events are out of scope. sCOOL Cups such as Freiburger sCOOL-Cup are `fixture_type=race` and stay in scope.

### Options

- `--skip-download` — rebuild master files from existing downloads only
- `--root PATH` — repository root (auto-detected by default)

## GitHub Actions

The workflow in `.github/workflows/scrape.yml` runs on Sunday, Monday, Thursday, and Saturday at 06:00 UTC, and can be triggered manually with an optional year. It commits new downloads and updated master files to the repository.

## Data formats

Downloads are Gateway JSON. One schema covers individual, team, relay, stage, KO final, aggregate, side-event, and supplement lists. Entries are either `type: individual` or `type: team` with `members[]`. Repeated relay legs keep each runner once. Times arrive as seconds and are stored as `m:ss` / `h:mm:ss`. When a time is missing, the Swiss status text is kept (`Po.f.`, `aufgeg.`, …). Birth years are stored as two digits.

Alternate views `legs`, `side_event_legs`, and `split_times` are not downloaded.

## Limitations

- School sCOOL fixtures (`fixture_type=scool`) are not scraped.
- Split times, GPS tracks, rankings, and start lists are not downloaded.
- Aggregate lists may have ranks and names with a null time; those rows are kept with an empty `time`.
- Existing JSON files are not re-fetched, so later result corrections stay unchanged until those files are replaced.

## Tests

```bash
pytest
```

## Dashboard (local preview)

The dashboard loads `aggregated-data/master-{year}.csv` via `fetch`, so it must be served over HTTP (not `file://`).

```bash
cd solv-scraper
python3 -m http.server 8765
```

Open [http://localhost:8765/](http://localhost:8765/) (or `/index.html`).

Ensure at least one `aggregated-data/master-YYYY.csv` exists (run the pipeline or use committed data). For screenshots: header banner, year selector, expanded event cards with rank badges.

Optional assets: `header.png` in the repo root for the club banner.

## Portfolio notes

- `downloaded-data/` and `aggregated-data/` can grow large; consider Git LFS or publishing releases instead of full history if clone size matters.
- Automated updates: see `.github/workflows/scrape.yml`.

## License

[MIT License](LICENSE). Result data originate from Swiss Orienteering; respect the source site’s terms when reusing data.
