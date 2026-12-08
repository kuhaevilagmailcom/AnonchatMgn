"""Yandex Music search adapter. Anonymous search; no subscription bypass."""
from functools import lru_cache
from pathlib import Path

from .music_requested import key, track_key
from .music_categories import valid_year


@lru_cache(maxsize=1)
def client():
    from yandex_music import Client
    return Client().init(timeout=15)


def release_year(track):
    years = []
    for album in getattr(track, "albums", None) or []:
        year = valid_year(getattr(album, "year", None))
        if year is None:
            date = str(getattr(album, "release_date", "") or "")
            year = valid_year(date[:4])
        if year is not None:
            years.append(year)
    return min(years) if years else None


def release_year_for_id(track_id):
    tracks = client().tracks([str(track_id)], timeout=15) or []
    return release_year(tracks[0]) if tracks else None


def chart_tracks():
    """Read the Russian chart via the library's documented chart endpoint."""
    info = client().chart("russia", timeout=20)
    chart = getattr(info, "chart", None)
    for short in getattr(chart, "tracks", None) or []:
        track = getattr(short, "track", None)
        if track is None or getattr(track, "available", None) is False:
            continue
        names = [a.name for a in getattr(track, "artists", []) or [] if a.name]
        if not names or not track.title:
            continue
        album = next(iter(getattr(track, "albums", None) or []), None)
        album_id = getattr(album, "id", None)
        url = (f"https://music.yandex.ru/album/{album_id}/track/{track.id}"
               if album_id else f"https://music.yandex.ru/track/{track.id}")
        yield {"artist": ", ".join(names), "title": track.title, "yandex_id": str(track.id),
               "source_url": url, "duration_ms": getattr(track, "duration_ms", None),
               "preview_duration_ms": getattr(track, "preview_duration_ms", None),
               "release_year": release_year(track), "categories": ["live_chart"]}


def find(artist, title):
    result = client().search(artist + " " + title, type_="track", timeout=15)
    tracks = getattr(getattr(result, "tracks", None), "results", None) or []
    for track in tracks:
        names = [a.name for a in (track.artists or []) if a.name]
        if not names or key(track.title or "") != key(title):
            continue
        if key(artist) not in {key(", ".join(names)), key(" & ".join(names))}:
            continue
        if track.available is False:
            continue
        album = next(iter(track.albums or []), None)
        album_id = getattr(album, "id", None)
        url = (f"https://music.yandex.ru/album/{album_id}/track/{track.id}"
               if album_id else f"https://music.yandex.ru/track/{track.id}")
        return {"artist": artist, "title": title, "yandex_id": str(track.id),
                "source_url": url, "duration_ms": track.duration_ms,
                "preview_duration_ms": track.preview_duration_ms,
                "release_year": release_year(track)}
    return None


def download_public_preview(track_id, destination):
    """Use only the anonymous client's MP3 preview; never authenticate or decrypt."""
    tracks = client().tracks([str(track_id)], timeout=15)
    if not tracks:
        raise ValueError("Track unavailable")
    track = tracks[0]
    infos = track.get_download_info(timeout=15) or []
    choices = sorted((i for i in infos if i.codec == "mp3" and i.bitrate_in_kbps),
                     key=lambda i: i.bitrate_in_kbps)
    if not choices:
        raise ValueError("No accessible MP3 preview")
    track.download(str(destination), codec="mp3",
                   bitrate_in_kbps=choices[0].bitrate_in_kbps, timeout=20)
    if Path(destination).stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Unexpected preview size")
