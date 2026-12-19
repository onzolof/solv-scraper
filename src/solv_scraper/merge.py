"""Merge downloaded JSON result files into per-year master files."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from solv_scraper.parse_result_list import parse_result_list
from solv_scraper.utils import (
    MASTER_COLUMNS,
    aggregated_data_dir,
    project_root,
)


def _load_meta(meta_path: Path, source_path: Path) -> dict[str, Any]:
    if meta_path.exists():
        return json.loads(meta_path.read_text(encoding="utf-8"))

    stem = source_path.stem
    event_date = stem[:10] if len(stem) >= 10 else ""
    slug = stem[11:] if len(stem) > 11 else stem
    return {
        "event_name": slug.replace("-", " "),
        "event_date": event_date,
        "event_location": "",
        "filename": source_path.name,
    }


def merge_file(source_path: Path) -> list[dict[str, Any]]:
    meta_path = source_path.with_suffix(source_path.suffix + ".meta.json")
    meta = _load_meta(meta_path, source_path)
    payload = json.loads(source_path.read_text(encoding="utf-8"))
    return parse_result_list(
        payload,
        event_name=meta.get("event_name", ""),
        event_date=meta.get("event_date", ""),
        event_location=meta.get("event_location", ""),
        source_file=meta.get("filename", source_path.name),
        format_slug=meta.get("format_slug", ""),
        discipline_slug=meta.get("discipline_slug", ""),
        list_type=meta.get("list_type", "default"),
    )


def run_merge(root: Path | None = None) -> list[Path]:
    root = root or project_root()
    data_dir = root / "downloaded-data"
    output_dir = aggregated_data_dir(root)

    all_rows: list[dict[str, Any]] = []
    source_paths = sorted(
        path
        for path in data_dir.glob("*.json")
        if not path.name.startswith(".") and not path.name.endswith(".meta.json")
    )
    for source_path in source_paths:
        rows = merge_file(source_path)
        all_rows.extend(rows)

    by_year: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in all_rows:
        event_date = (row.get("event_date") or "").strip()
        year = event_date[:4] if len(event_date) >= 4 and event_date[:4].isdigit() else "unknown"
        by_year[year].append(row)

    written_paths: list[Path] = []
    for year in sorted(by_year):
        output_path = output_dir / f"master-{year}.csv"
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=MASTER_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            for row in by_year[year]:
                rank = row.get("rank")
                row["rank"] = "" if rank is None else str(rank)
                writer.writerow(row)
        written_paths.append(output_path)
        print(f"Wrote {len(by_year[year])} rows to {output_path}")

    return written_paths
