"""Download result lists from the Swiss Orienteering Gateway API."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import requests

from solv_scraper.parse_index import (
    EventListing,
    ResultListRef,
    parse_fixtures_payload,
    select_result_lists,
)
from solv_scraper.utils import (
    GATEWAY_BASE_URL,
    USER_AGENT,
    downloaded_data_dir,
    slugify_event_name,
)

FIXTURES_PATH = "/api/v1/public/activities/fixtures"
RESULT_LIST_PATH = "/api/v1/public/activities/result-lists/{list_id}"
PER_PAGE = 250
MIN_INTERVAL_SEC = 1.05
MAX_RETRIES = 4


class GatewayClient:
    """HTTP client with pacing and 429 retry for the public Gateway API."""

    def __init__(
        self,
        session: requests.Session | None = None,
        *,
        base_url: str = GATEWAY_BASE_URL,
        min_interval_sec: float = MIN_INTERVAL_SEC,
    ) -> None:
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            }
        )
        self.base_url = base_url.rstrip("/")
        self.min_interval_sec = min_interval_sec
        self._last_request_at = 0.0

    def _pace(self) -> None:
        if self.min_interval_sec <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        remaining = self.min_interval_sec - elapsed
        if remaining > 0:
            time.sleep(remaining)

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        last_error: Exception | None = None
        for attempt in range(MAX_RETRIES):
            self._pace()
            try:
                response = self.session.get(url, params=params, timeout=60)
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_error = exc
                time.sleep(2 * (attempt + 1))
                continue
            self._last_request_at = time.monotonic()
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 60.0
                time.sleep(wait)
                last_error = requests.HTTPError("429 Too Many Requests", response=response)
                continue
            response.raise_for_status()
            return response.json()
        if last_error:
            raise last_error
        raise RuntimeError(f"Failed to fetch {url}")


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def list_filename(event: EventListing, result_list: ResultListRef) -> str:
    slug = slugify_event_name(event.event_name)
    if result_list.list_type == "default":
        return f"{event.event_date}-{slug}.json"
    return f"{event.event_date}-{slug}-{result_list.list_type}.json"


def _downloaded_list_ids(data_dir: Path) -> set[str]:
    ids: set[str] = set()
    for meta_path in data_dir.glob("*.json.meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        list_id = meta.get("result_list_id")
        if list_id:
            ids.add(str(list_id))
    return ids


def _unique_filename(data_dir: Path, event: EventListing, result_list: ResultListRef) -> str:
    filename = list_filename(event, result_list)
    path = data_dir / filename
    if not path.exists():
        return filename
    meta_path = data_dir / f"{filename}.meta.json"
    if not meta_path.exists():
        return filename
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return filename
    if meta.get("result_list_id") == result_list.list_id:
        return filename
    suffix = slugify_event_name(event.event_location) if event.event_location else result_list.list_id[-8:]
    stem = filename[:-5]
    return f"{stem}-{suffix}.json"


def fetch_year_fixtures(client: GatewayClient, year: int) -> list[EventListing]:
    events: list[EventListing] = []
    page = 1
    while True:
        payload = client.get_json(
            FIXTURES_PATH,
            params={
                "year": year,
                "fixture_type": "race",
                "only_with": "result_list",
                "per_page": PER_PAGE,
                "page": page,
                "sort_column": "start_date",
                "sort_order": "asc",
            },
        )
        events.extend(parse_fixtures_payload(payload))
        meta = payload.get("meta") or {}
        last_page = int(meta.get("last_page") or 1)
        if page >= last_page:
            break
        page += 1
    return events


def download_year(
    client: GatewayClient,
    year: int,
    data_dir: Path,
) -> tuple[int, int]:
    """Download missing result lists for a year. Returns (downloaded, skipped)."""
    events = fetch_year_fixtures(client, year)

    downloaded = 0
    skipped = 0
    downloaded_ids = _downloaded_list_ids(data_dir)

    for event in events:
        for result_list in select_result_lists(event):
            filename = _unique_filename(data_dir, event, result_list)
            json_path = data_dir / filename
            meta_path = data_dir / f"{filename}.meta.json"

            if result_list.list_id in downloaded_ids or json_path.exists():
                skipped += 1
                print(f"Skipped (exists): {filename} — {event.event_name}")
                continue

            payload = client.get_json(RESULT_LIST_PATH.format(list_id=result_list.list_id))
            json_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            meta = {
                "fixture_id": event.fixture_id,
                "result_list_id": result_list.list_id,
                "list_type": result_list.list_type,
                "event_date": event.event_date,
                "event_name": event.event_name,
                "event_location": event.event_location,
                "format_slug": event.format_slug,
                "discipline_slug": event.discipline_slug,
                "filename": filename,
            }
            meta_path.write_text(
                json.dumps(meta, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            downloaded += 1
            downloaded_ids.add(result_list.list_id)
            label = event.event_name
            if result_list.list_type != "default":
                label = f"{label} ({result_list.list_type})"
            print(f"Downloaded: {filename} — {label}")

    return downloaded, skipped


def run_download(year: int, root: Path | None = None) -> None:
    data_dir = downloaded_data_dir(root)
    client = GatewayClient(_session())
    years = [year, year - 1]
    total_downloaded = 0
    total_skipped = 0

    for y in years:
        downloaded, skipped = download_year(client, y, data_dir)
        total_downloaded += downloaded
        total_skipped += skipped
        print(f"Year {y}: downloaded {downloaded}, skipped {skipped}")

    print(f"Total: downloaded {total_downloaded}, skipped {total_skipped}")
