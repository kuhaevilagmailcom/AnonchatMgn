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
HIT_TAGS = {"tiktok_1", "tiktok_2", "radio_2013_2018", "charts_2023_2024"}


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
    tags = {track_key(t): set(t.get("categories", [])) for t in requested_tracks()}
    try:
        index = json.loads((root / "yandex_index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {}
    years = {}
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
        return bool(tags & {"tiktok_1", "tiktok_2"})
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


def category_title(track):
    return CATEGORIES.get(track.get("game_category"), CATEGORIES["all"])
