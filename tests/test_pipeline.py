import csv
import json
from datetime import date
from pathlib import Path

from solv_scraper.affinity_export import run_affinity_export
from solv_scraper.filter_club import run_filter
from solv_scraper.merge import run_merge

FIXTURES = Path(__file__).parent / "fixtures"


def test_merge_filter_affinity(tmp_path):
    data_dir = tmp_path / "downloaded-data"
    data_dir.mkdir()
    json_path = data_dir / "2026-04-15-test-ol.json"
    json_path.write_text(
        json.dumps(
            {
                "data": {
                    "type": "default",
                    "result_list_classes": [
                        {
                            "short_name": "H40",
                            "course_length": 5300,
                            "course_climb": 0,
                            "course_control_count": 22,
                            "entries": [
                                {
                                    "type": "individual",
                                    "firstname": "Test",
                                    "lastname": "Runner",
                                    "birth_year": 1986,
                                    "city": "Appenzell",
                                    "clubs": [{"name": {"de": "OLG St. Gallen/App."}}],
                                    "time": "3600.000",
                                    "position": 3,
                                }
                            ],
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    (data_dir / f"{json_path.name}.meta.json").write_text(
        json.dumps(
            {
                "event_name": "Test OL",
                "event_date": "2026-04-15",
                "event_location": "Test Area",
                "filename": json_path.name,
                "format_slug": "individual",
                "discipline_slug": "foot",
                "list_type": "default",
            }
        ),
        encoding="utf-8",
    )

    run_merge(tmp_path)
    run_filter(tmp_path)
    run_affinity_export(tmp_path, reference_date=date(2026, 5, 30))

    agg_dir = tmp_path / "aggregated-data"
    master = agg_dir / "master-2026.csv"
    top_ten = agg_dir / "master-top-ten.csv"
    affinity = agg_dir / "master-affinity.txt"
    assert master.exists()
    with master.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    with top_ten.open(encoding="utf-8") as handle:
        top_rows = list(csv.DictReader(handle))
    assert len(top_rows) == 1
    assert top_rows[0]["rank"] == "3"
    affinity_text = affinity.read_text(encoding="utf-8")
    assert "Test OL" in affinity_text
    assert "H40\t3.\tTest Runner" in affinity_text
