"""Parse Gateway fixture listings for race result downloads."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SKIP_LIST_TYPES = frozenset({"legs", "side_event_legs", "split_times"})


def translatable_text(value: Any) -> str:
    """Return the German string from a translatable object, or empty."""
    if not value:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        text = value.get("de") or next((v for v in value.values() if v), "")
        return str(text).strip()
    return str(value).strip()


@dataclass(frozen=True)
class ResultListRef:
    list_id: str
    list_type: str
    name: str = ""


@dataclass(frozen=True)
class EventListing:
    fixture_id: str
    event_date: str
    event_name: str
    event_location: str
    format_slug: str
    discipline_slug: str
    result_lists: tuple[ResultListRef, ...] = field(default_factory=tuple)


def parse_fixtures_payload(payload: dict[str, Any]) -> list[EventListing]:
    """Extract race fixtures from a Gateway fixtures response."""
    events: list[EventListing] = []
    for item in payload.get("data") or []:
        lists = []
        for published in item.get("published_result_lists") or []:
            list_id = published.get("id")
            if not list_id:
                continue
            lists.append(
                ResultListRef(
                    list_id=str(list_id),
                    list_type=str(published.get("type") or "default"),
                    name=translatable_text(published.get("name")),
                )
            )
        events.append(
            EventListing(
                fixture_id=str(item.get("id") or ""),
                event_date=str(item.get("start_date") or ""),
                event_name=translatable_text(item.get("name")),
                event_location=translatable_text(item.get("map_name")),
                format_slug=str(item.get("format_slug") or ""),
                discipline_slug=str(item.get("discipline_slug") or ""),
                result_lists=tuple(lists),
            )
        )
    return events


def select_result_lists(event: EventListing) -> list[ResultListRef]:
    """Keep overall lists; drop leg and split-time alternate views."""
    return [item for item in event.result_lists if item.list_type not in SKIP_LIST_TYPES]
