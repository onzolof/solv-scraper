import json
from pathlib import Path

from solv_scraper.parse_index import parse_fixtures_payload, select_result_lists

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_fixtures_payload_reads_race_fields():
    payload = json.loads((FIXTURES / "fixtures_2026_page.json").read_text(encoding="utf-8"))
    events = parse_fixtures_payload(payload)
    assert len(events) == 4
    samichlaus = events[0]
    assert samichlaus.fixture_id == "01a26f9d-79a9-7235-830e-f15ae3910fdc"
    assert samichlaus.event_date == "2026-12-05"
    assert samichlaus.event_name == "Zuger Samichlaus OL"
    assert samichlaus.event_location == "Steinhauserwald"
    assert samichlaus.format_slug == "individual"
    assert samichlaus.discipline_slug == "foot"


def test_select_result_lists_skips_legs_and_splits_but_keeps_final_stage_and_side_event():
    payload = json.loads((FIXTURES / "fixtures_2026_page.json").read_text(encoding="utf-8"))
    events = parse_fixtures_payload(payload)

    winter = next(e for e in events if e.event_name == "Winter Stadt OL")
    winter_types = [item.list_type for item in select_result_lists(winter)]
    assert winter_types == ["default", "final"]

    simm = next(e for e in events if e.event_name.startswith("SIMM"))
    assert [item.list_type for item in select_result_lists(simm)] == ["stage-1", "stage-2"]
    assert simm.event_location == ""

    pfingst = next(e for e in events if e.event_date == "2026-05-23")
    assert [item.list_type for item in select_result_lists(pfingst)] == ["side_event"]
