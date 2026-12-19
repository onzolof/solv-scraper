import csv
import json
from pathlib import Path

from solv_scraper.merge import merge_file, run_merge

FIXTURES = Path(__file__).parent / "fixtures"


def test_merge_file_reads_json_result_list(tmp_path):
    src = FIXTURES / "result_individual.json"
    json_path = tmp_path / "2026-01-17-ski-ol-sm-sprint.json"
    json_path.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    meta = {
        "event_name": "Ski-OL SM Sprint",
        "event_date": "2026-01-17",
        "event_location": "Bürchen/Zeneggen",
        "filename": json_path.name,
        "format_slug": "individual",
        "discipline_slug": "ski",
        "list_type": "default",
    }
    (tmp_path / f"{json_path.name}.meta.json").write_text(
        json.dumps(meta), encoding="utf-8"
    )
    rows = merge_file(json_path)
    assert len(rows) == 2
    assert rows[0]["event_location"] == "Bürchen/Zeneggen"
    assert rows[0]["source_file"] == json_path.name


def test_run_merge_reads_json_and_ignores_legacy_csv(tmp_path):
    data_dir = tmp_path / "downloaded-data"
    data_dir.mkdir()

    csv_path = data_dir / "2026-04-15-test-ol.csv"
    csv_path.write_bytes(
        (
            "Kategorie;Laenge;Steigung;PoAnz;Rang;Name;Jahrgang;Ort;Club;Zeit\n"
            "H40;5.3;0;22;3;Legacy Csv Runner;40;Appenzell;OLG St. Gallen/App.;1:00:00\n"
        ).encode("iso-8859-1")
    )

    json_path = data_dir / "2026-01-17-ski-ol-sm-sprint.json"
    json_path.write_text(
        (FIXTURES / "result_individual.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (data_dir / f"{json_path.name}.meta.json").write_text(
        json.dumps(
            {
                "event_name": "Ski-OL SM Sprint",
                "event_date": "2026-01-17",
                "event_location": "Bürchen/Zeneggen",
                "filename": json_path.name,
                "format_slug": "individual",
                "discipline_slug": "ski",
                "list_type": "default",
            }
        ),
        encoding="utf-8",
    )

    run_merge(tmp_path)
    master = tmp_path / "aggregated-data" / "master-2026.csv"
    with master.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    names = {row["name"] for row in rows}
    assert "Lavio Müller" in names
    assert "Legacy Csv Runner" not in names
