"""Exact requested playlist matching, independent of any music provider."""
import json
import re
import unicodedata
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "assets/music/requested_tracks.json"


def key(value):
    value = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    return " ".join(re.findall(r"\w+", value))


def track_key(track):
    return key(track["artist"]), key(track["title"])


def requested_tracks():
    with MANIFEST.open(encoding="utf-8") as file:
        return json.load(file)


def requested_keys():
    return {track_key(track) for track in requested_tracks()}


def is_requested(track, keys):
    return track_key(track) in keys
