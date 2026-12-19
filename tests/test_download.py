import json
from pathlib import Path
from unittest.mock import Mock

from solv_scraper.download import GatewayClient, download_year, list_filename
from solv_scraper.parse_index import parse_fixtures_payload, select_result_lists

FIXTURES = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, payload, status_code=200, headers=None):
        self._payload = payload
        self.status_code = status_code
        self.headers = headers or {}
        self.content = json.dumps(payload).encode("utf-8")

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_download_year_keeps_same_name_events_apart(tmp_path, monkeypatch):
    monkeypatch.setattr("solv_scraper.download.time.sleep", lambda seconds: None)
    fixtures_payload = {
        "data": [
            {
                "id": "fix-a",
                "start_date": "2024-10-06",
                "name": {"de": "Swiss O Days Champex-Lac"},
                "map_name": {"de": "Val d'Arpette"},
                "format_slug": "individual",
                "discipline_slug": "foot",
                "published_result_lists": [{"id": "list-a", "type": "default", "name": {}}],
            },
            {
                "id": "fix-b",
                "start_date": "2024-10-06",
                "name": {"de": "Swiss O Days Champex-Lac"},
                "map_name": {"de": "Val de Champey"},
                "format_slug": "individual",
                "discipline_slug": "foot",
                "published_result_lists": [{"id": "list-b", "type": "default", "name": {}}],
            },
        ],
        "meta": {"last_page": 1},
    }
    result_payload = json.loads((FIXTURES / "result_individual.json").read_text(encoding="utf-8"))
    session = Mock()

    def fake_get(url, params=None, timeout=60):
        if url.endswith("/activities/fixtures"):
            return FakeResponse(fixtures_payload)
        return FakeResponse(result_payload)

    session.get.side_effect = fake_get
    client = GatewayClient(session, min_interval_sec=0)
    downloaded, skipped = download_year(client, 2024, tmp_path)
    json_files = sorted(p.name for p in tmp_path.glob("*.json") if not p.name.endswith(".meta.json"))
    assert downloaded == 2
    assert skipped == 0
    assert len(json_files) == 2


def test_list_filename_default_and_extra_types():
    payload = json.loads((FIXTURES / "fixtures_2026_page.json").read_text(encoding="utf-8"))
    events = parse_fixtures_payload(payload)
    winter = next(e for e in events if e.event_name == "Winter Stadt OL")
    selected = select_result_lists(winter)
    assert list_filename(winter, selected[0]) == "2026-01-11-winter-stadt-ol.json"
    assert list_filename(winter, selected[1]) == "2026-01-11-winter-stadt-ol-final.json"


def test_gateway_client_retries_after_timeout(monkeypatch):
    monkeypatch.setattr("solv_scraper.download.time.sleep", lambda seconds: None)
    session = Mock()
    session.get.side_effect = [
        __import__("requests").exceptions.ReadTimeout("timed out"),
        FakeResponse({"data": [], "meta": {"last_page": 1}}),
    ]
    client = GatewayClient(session, min_interval_sec=0)
    payload = client.get_json("/api/v1/public/activities/fixtures", params={"year": 2026})
    assert payload["data"] == []
    assert session.get.call_count == 2


def test_gateway_client_retries_after_429(monkeypatch):
    sleeps = []
    monkeypatch.setattr("solv_scraper.download.time.sleep", lambda seconds: sleeps.append(seconds))

    session = Mock()
    session.get.side_effect = [
        FakeResponse({"error": "slow down"}, status_code=429, headers={"Retry-After": "2"}),
        FakeResponse({"data": [], "meta": {"last_page": 1}}),
    ]
    client = GatewayClient(session, min_interval_sec=0)
    payload = client.get_json("/api/v1/public/activities/fixtures", params={"year": 2026})
    assert payload["data"] == []
    assert session.get.call_count == 2
    assert 2 in sleeps


def test_download_year_writes_json_and_ignores_legacy_csv(tmp_path, monkeypatch):
    monkeypatch.setattr("solv_scraper.download.time.sleep", lambda seconds: None)
    fixtures_payload = json.loads((FIXTURES / "fixtures_2026_page.json").read_text(encoding="utf-8"))
    result_payload = json.loads((FIXTURES / "result_individual.json").read_text(encoding="utf-8"))

    existing_csv = tmp_path / "2026-12-05-zuger-samichlaus-ol.csv"
    existing_csv.write_text("legacy", encoding="utf-8")
    existing_json = tmp_path / "2026-01-11-winter-stadt-ol.json"
    existing_json.write_text("{}", encoding="utf-8")

    session = Mock()

    def fake_get(url, params=None, timeout=60):
        if url.endswith("/activities/fixtures"):
            return FakeResponse(fixtures_payload)
        return FakeResponse(result_payload)

    session.get.side_effect = fake_get
    client = GatewayClient(session, min_interval_sec=0)
    downloaded, skipped = download_year(client, 2026, tmp_path)

    assert skipped == 1
    assert downloaded == 5
    assert (tmp_path / "2026-12-05-zuger-samichlaus-ol.json").exists()
    assert (tmp_path / "2026-01-11-winter-stadt-ol-final.json").exists()
    assert (tmp_path / "2026-08-08-simm-swiss-international-mountain-marathon-stage-1.json").exists()
    assert (tmp_path / "2026-08-08-simm-swiss-international-mountain-marathon-stage-2.json").exists()
    assert (tmp_path / "2026-05-23-pfingststaffel-side_event.json").exists()
    assert existing_json.read_text(encoding="utf-8") == "{}"

    meta = json.loads(
        (tmp_path / "2026-12-05-zuger-samichlaus-ol.json.meta.json").read_text(encoding="utf-8")
    )
    assert meta["event_location"] == "Steinhauserwald"
    assert meta["list_type"] == "default"
    assert meta["fixture_id"] == "01a26f9d-79a9-7235-830e-f15ae3910fdc"
