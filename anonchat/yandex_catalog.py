"""Yandex Music search adapter. Anonymous search; no subscription bypass."""
from functools import lru_cache

from .music_requested import key, track_key


@lru_cache(maxsize=1)
def client():
    from yandex_music import Client
    return Client().init(timeout=15)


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
                "preview_duration_ms": track.preview_duration_ms}
    return None
