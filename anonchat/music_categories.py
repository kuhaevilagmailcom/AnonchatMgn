"""Music categories based on user playlists and catalog release metadata."""
from __future__ import annotations

import json
from pathlib import Path
from .music_requested import requested_tracks, track_key

CATEGORIES = {
    "all": "Все песни",
    "tiktok": "TikTok хиты",
    "hits": "Популярные хиты",
    "rap": "Русский рэп",
    "2013_2018": "Хиты 2013–2018",
    "2019_2022": "Хиты 2019–2022",
    "2023_2024": "Хиты 2023–2024",
    "2025_2026": "Хиты 2025–2026",
    "retro": "Старые песни (до 2013)",
}
HIT_TAGS = {"tiktok_1", "tiktok_2", "radio_2013_2018", "charts_2023_2024", "tiktok", "curated_hits", "live_chart"}


def valid_year(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        year = value
    elif isinstance(value, str) and len(value) == 4 and value.isascii() and value.isdigit():
        year = int(value)
    else:
        return None
    return year if 1900 <= year <= 2100 else None


def catalog_metadata(root: Path):
    targets = requested_tracks()
    tags = {track_key(t): set(t.get("categories", [])) for t in targets}
    try:
        index = json.loads((root / "yandex_index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {}
    years = {track_key(t): year for t in targets if (year := valid_year(t.get("release_year"))) is not None}
    if isinstance(index, dict):
        for entry in index.values():
            match = entry.get("match") if isinstance(entry, dict) else None
            if (isinstance(match, dict) and isinstance(match.get("artist"), str)
                    and isinstance(match.get("title"), str)):
                year = valid_year(match.get("release_year"))
                if year is not None:
                    years[track_key(match)] = year
    return tags, years


def enrich_track(track, tags, years):
    key = track_key(track)
    return {**track, "categories": sorted(tags.get(key, set())),
            "release_year": valid_year(track.get("release_year")) or years.get(key)}


def category_matches(track, category):
    tags = set(track.get("categories") or [])
    year = valid_year(track.get("release_year"))
    if category == "all":
        return True
    if category == "tiktok":
        return bool(tags & {"tiktok_1", "tiktok_2", "tiktok"})
    if category == "hits":
        return bool(tags & HIT_TAGS)
    if category == "rap":
        return "rap" in tags
    if category == "retro":
        return year is not None and year < 2013
    if category not in CATEGORIES:
        return False
    start, end = map(int, category.split("_"))
    if year is not None:
        return start <= year <= end
    # A curated era playlist is useful even before release metadata arrives.
    # Do not infer years for rap or TikTok tracks without dated metadata.
    return ((category == "2013_2018" and "radio_2013_2018" in tags)
            or (category == "2023_2024" and "charts_2023_2024" in tags))


def category_pool(tracks, category):
    return [t for t in tracks if category_matches(t, category)]


def priority_order(tracks, ready):
    """Round-robin scarce pools first, retaining the rest of the queue."""
    remaining = list(tracks)
    groups = sorted((c for c in CATEGORIES if c != "all"),
                    key=lambda c: len(category_pool(ready, c)))
    queues = {c: iter(category_pool(remaining, c)) for c in groups}
    seen = set()
    ordered = []
    # Spread the first few dozen searches across underfilled categories.
    for _ in range(12):
        for c in groups:
            for track in queues[c]:
                ident = track_key(track)
                if ident not in seen:
                    seen.add(ident)
                    ordered.append(track)
                    break
    return ordered + [t for t in remaining if track_key(t) not in seen]


def category_title(track):
    return CATEGORIES.get(track.get("game_category"), CATEGORIES["all"])
