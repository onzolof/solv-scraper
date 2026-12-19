"""Parse Gateway result-list JSON into master rows."""

from __future__ import annotations

import json
from typing import Any

from solv_scraper.parse_index import translatable_text


def format_seconds(value: Any) -> str:
    """Convert API seconds to m:ss or h:mm:ss."""
    if value is None or value == "":
        return ""
    total = int(float(value))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def format_birth_year(value: Any) -> str:
    if value is None or value == "":
        return ""
    return f"{int(value) % 100:02d}"


def person_name(entry: dict[str, Any]) -> str:
    parts = [str(entry.get("firstname") or "").strip(), str(entry.get("lastname") or "").strip()]
    return " ".join(part for part in parts if part)


def club_text(clubs: Any) -> str:
    names: list[str] = []
    for club in clubs or []:
        name = translatable_text(club.get("name") if isinstance(club, dict) else club)
        if name:
            names.append(name)
    return "/".join(names)


def _result_time(entry: dict[str, Any]) -> str:
    formatted = format_seconds(entry.get("time"))
    if formatted:
        return formatted
    return str(entry.get("swiss_status_text") or "").strip()


def _course_meta(category: dict[str, Any], *, format_slug: str, discipline_slug: str, list_type: str) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "laenge": category.get("course_length") if category.get("course_length") is not None else "",
        "steigung": category.get("course_climb") if category.get("course_climb") is not None else "",
        "poanz": category.get("course_control_count") if category.get("course_control_count") is not None else "",
        "list_type": list_type,
    }
    if format_slug:
        meta["format"] = format_slug
    if discipline_slug:
        meta["discipline"] = discipline_slug
    return meta


def _row(
    *,
    event_name: str,
    event_date: str,
    event_location: str,
    source_file: str,
    category: str,
    rank: int | None,
    name: str,
    year_of_birth: str,
    runner_location: str,
    club: str,
    time: str,
    meta: dict[str, Any],
) -> dict[str, Any]:
    return {
        "event_name": event_name,
        "event_date": event_date,
        "event_location": event_location,
        "event_meta": json.dumps(meta, ensure_ascii=False),
        "category": category,
        "rank": rank,
        "name": name,
        "year_of_birth": year_of_birth,
        "runner_location": runner_location,
        "club": club,
        "time": time,
        "source_file": source_file,
    }


def parse_result_list(
    payload: dict[str, Any],
    *,
    event_name: str,
    event_date: str,
    event_location: str,
    source_file: str,
    format_slug: str = "",
    discipline_slug: str = "",
    list_type: str = "default",
) -> list[dict[str, Any]]:
    """Convert a Gateway result-list payload into master rows."""
    detail = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    rows: list[dict[str, Any]] = []
    resolved_list_type = list_type or str(detail.get("type") or "default")

    for category in detail.get("result_list_classes") or []:
        category_name = str(category.get("short_name") or "").strip()
        meta = _course_meta(
            category,
            format_slug=format_slug,
            discipline_slug=discipline_slug,
            list_type=resolved_list_type,
        )
        for entry in category.get("entries") or []:
            if entry.get("type") == "team":
                members = entry.get("members") or []
                names: list[str] = []
                years: list[str] = []
                seen: set[str] = set()
                for member in members:
                    name = person_name(member)
                    if not name or name in seen:
                        continue
                    seen.add(name)
                    names.append(name)
                    if member.get("birth_year") is not None:
                        years.append(format_birth_year(member.get("birth_year")))
                club = club_text(entry.get("clubs")) or translatable_text(entry.get("name"))
                rank = entry.get("position")
                rows.append(
                    _row(
                        event_name=event_name,
                        event_date=event_date,
                        event_location=event_location,
                        source_file=source_file,
                        category=category_name,
                        rank=rank if isinstance(rank, int) else None,
                        name=", ".join(names),
                        year_of_birth=", ".join(years),
                        runner_location="",
                        club=club,
                        time=_result_time(entry),
                        meta=meta,
                    )
                )
                continue

            rank = entry.get("position")
            rows.append(
                _row(
                    event_name=event_name,
                    event_date=event_date,
                    event_location=event_location,
                    source_file=source_file,
                    category=category_name,
                    rank=rank if isinstance(rank, int) else None,
                    name=person_name(entry),
                    year_of_birth=format_birth_year(entry.get("birth_year")),
                    runner_location=str(entry.get("city") or "").strip(),
                    club=club_text(entry.get("clubs")),
                    time=_result_time(entry),
                    meta=meta,
                )
            )
    return rows
