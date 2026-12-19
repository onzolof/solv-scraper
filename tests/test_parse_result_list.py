import json
from pathlib import Path

from solv_scraper.parse_result_list import parse_result_list

FIXTURES = Path(__file__).parent / "fixtures"


def _parse(name: str, **overrides):
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    kwargs = {
        "event_name": "Test Event",
        "event_date": "2026-01-17",
        "event_location": "Test Map",
        "source_file": name,
        "format_slug": "individual",
        "discipline_slug": "ski",
        "list_type": "default",
    }
    kwargs.update(overrides)
    return parse_result_list(payload, **kwargs)


def test_parse_individual_formats_time_and_two_digit_year():
    rows = _parse("result_individual.json")
    assert len(rows) == 2
    winner = rows[0]
    assert winner["category"] == "HE"
    assert winner["rank"] == 1
    assert winner["name"] == "Lavio Müller"
    assert winner["year_of_birth"] == "07"
    assert winner["runner_location"] == "Einsiedeln"
    assert winner["club"] == "OLG Galgenen/Goldau"
    assert winner["time"] == "17:12"
    meta = json.loads(winner["event_meta"])
    assert meta["laenge"] == 3990
    assert meta["discipline"] == "ski"
    assert meta["list_type"] == "default"


def test_parse_individual_uses_swiss_status_when_time_missing():
    rows = _parse("result_individual.json")
    missed = rows[1]
    assert missed["rank"] is None
    assert missed["time"] == "Po.f."
    assert missed["club"] == "OLG St.Gallen/Appenzell"


def test_parse_team_joins_member_names_and_falls_back_to_team_name():
    rows = _parse(
        "result_team.json",
        format_slug="team",
        discipline_slug="foot",
        event_name="Schweizer Team-OL Meisterschaft",
    )
    assert len(rows) == 1
    assert rows[0]["name"] == "Fionn Ernst, Mäx Lombriser, Emil Holmberg"
    assert rows[0]["year_of_birth"] == "16, 16, 16"
    assert rows[0]["club"] == "OLV Baselland"
    assert rows[0]["time"] == "17:58"
    assert json.loads(rows[0]["event_meta"])["format"] == "team"


def test_parse_relay_joins_members_and_formats_hour_time():
    rows = _parse(
        "result_relay.json",
        format_slug="relay",
        discipline_slug="foot",
    )
    assert rows[0]["name"] == "Mael Anderegg, Mattis Wegmüller, Aimon Schwarz"
    assert rows[0]["year_of_birth"] == "14, 14, 15"
    assert rows[0]["club"] == "OLG Thun / OLG Hondrich"
    assert rows[0]["time"] == "1:23:51"


def test_parse_relay_collapses_repeated_leg_members():
    rows = _parse(
        "result_relay_repeated_legs.json",
        format_slug="relay",
        discipline_slug="foot",
    )
    assert rows[0]["name"] == "Timo Tantanini, Loic Fäh, Thomas Curiger"
    assert rows[0]["year_of_birth"] == "98, 99, 97"


def test_parse_mixed_individual_and_team_entries():
    rows = _parse("result_mixed.json", event_name="Zuger Samichlaus OL")
    assert [row["name"] for row in rows] == [
        "Claude Müller Werder",
        "Alex Somieski, Nina Beispiel",
    ]
    assert rows[0]["time"] == "40:32"
    assert rows[1]["club"] == "Team"


def test_parse_scool_cup_team_row():
    rows = _parse("result_scool_cup.json", format_slug="individual")
    assert rows[0]["category"] == "DC"
    assert rows[0]["name"] == "Norah Mertenat, Alissa Francey, Camila Vargas"
    assert rows[0]["club"] == "Ecole APV"
    assert rows[0]["time"] == "20:29"


def test_parse_bike_individual_uses_same_schema():
    rows = _parse(
        "result_bike.json",
        discipline_slug="bike",
        event_name="Ostschweizer Bike-OL",
    )
    assert rows[0]["name"] == "Bike Winner"
    assert rows[0]["year_of_birth"] == "98"
    assert rows[0]["time"] == "31:05"
    assert json.loads(rows[0]["event_meta"])["discipline"] == "bike"


def test_parse_aggregate_keeps_rank_when_time_is_null():
    rows = _parse("result_aggregate.json", list_type="aggregate")
    assert len(rows) == 1
    assert rows[0]["rank"] == 1
    assert rows[0]["name"] == "Vera Schwab"
    assert rows[0]["time"] == ""
    assert json.loads(rows[0]["event_meta"])["list_type"] == "aggregate"
