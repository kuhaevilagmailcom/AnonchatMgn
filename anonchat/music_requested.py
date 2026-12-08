"""Exact requested playlist matching, independent of any music provider."""
import json
import os
import re
import unicodedata
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "assets/music/requested_tracks.json"
EXTRA_MANIFEST = MANIFEST.with_name("expanded_tracks.json")


def discovery_path():
    return Path(os.getenv("MUSIC_CATALOG", "data/music/catalog.json")).resolve().parent / "discovered_tracks.json"


def discovery_revision():
    try:
        return discovery_path().stat().st_mtime_ns
    except OSError:
        return 0


def key(value):
    value = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    return " ".join(re.findall(r"\w+", value))


def track_key(track):
    return key(track["artist"]), key(track["title"])


def original_tracks():
    with MANIFEST.open(encoding="utf-8") as file:
        return json.load(file)


def requested_tracks():
    """Merge curated playlists and persisted discovery; duplicates share their tags."""
    merged = {}
    for path in (MANIFEST, EXTRA_MANIFEST, discovery_path()):
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            if path == MANIFEST:
                raise
            continue
        if not isinstance(rows, list):
            continue
        for item in rows:
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                      for k in ("artist", "title")):
                continue
            tags = item.get("categories")
            tags = [v for v in tags if isinstance(v, str)] if isinstance(tags, list) else []
            row = merged.setdefault(track_key(item), {"artist": item["artist"], "title": item["title"], "categories": []})
            row["categories"] = sorted(set(row["categories"]) | set(tags))
            if item.get("release_year") and not row.get("release_year"):
                row["release_year"] = item["release_year"]
    return list(merged.values())


def requested_keys():
    return {track_key(track) for track in requested_tracks()}


def is_requested(track, keys):
    return track_key(track) in keys
