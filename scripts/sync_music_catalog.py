"""Refresh a searchable, authorized music provider without blocking Telegram polling."""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from scripts.build_music_catalog import build
from scripts.seed_music_catalog import seed

log = logging.getLogger("music-sync")
DEST = Path("data/music").resolve()
USER_AGENT = "AnonchatMgn-MusicGame/2.0 (https://github.com/kuhaevilagmailcom/AnonchatMgn)"
MAX_BYTES = 25 * 1024 * 1024


def json_get(url, params, token=""):
    if urlsplit(url).scheme != "https":
        raise ValueError("Provider must use HTTPS")
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(url + ("&" if "?" in url else "?") + urlencode(params), headers=headers)
    with urlopen(req, timeout=25) as response:
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("Unsafe provider redirect")
        return json.loads(response.read(4 * 1024 * 1024))


def jamendo_tracks(client_id, query, limit):
    params = {"client_id": client_id, "format": "json", "limit": min(limit, 200),
              "order": "popularity_week", "audioformat": "mp32", "include": "licenses"}
    if query:
        params["search"] = query
    data = json_get("https://api.jamendo.com/v3.0/tracks/", params)
    if data.get("headers", {}).get("status") != "success":
        raise ValueError("Jamendo API returned an error")
    for item in data.get("results", []):
        license_url = str(item.get("license_ccurl", ""))
        match = re.fullmatch(r"https?://creativecommons\.org/licenses/by/(2\.0|2\.5|3\.0|4\.0)/?", license_url)
        if not match or item.get("audiodownload_allowed") is not True:
            continue
        if not item.get("audiodownload") or int(item.get("duration") or 0) < 30:
            continue
        yield {"id": "jamendo:" + str(item["id"]), "title": item["name"],
               "artist": item["artist_name"], "audio_url": item["audiodownload"],
               "permission_confirmed": True, "full_track_permission": True,
               "license": "CC BY " + match.group(1), "credit": item["artist_name"],
               "source_url": item.get("shareurl") or "https://www.jamendo.com/track/" + str(item["id"]),
               "provider": "jamendo"}


def provider_tracks(query, limit):
    url = os.getenv("MUSIC_PROVIDER_URL", "").strip()
    if url:
        data = json_get(url, {"q": query, "limit": limit}, os.getenv("MUSIC_PROVIDER_TOKEN", ""))
        if not isinstance(data, list):
            raise ValueError("Licensed provider must return an array")
        for track in data[:limit]:
            if isinstance(track, dict):
                yield {**track, "provider": "licensed", "id": "licensed:" + str(track.get("id", ""))}
    client = os.getenv("MUSIC_JAMENDO_CLIENT_ID", "").strip()
    if client:
        yield from jamendo_tracks(client, query, limit)


def allowed(track):
    return (
        track.get("permission_confirmed") is True
        and all(isinstance(track.get(k), str) and track[k].strip()
                for k in ("id", "title", "artist", "audio_url", "license", "credit", "source_url"))
        and urlsplit(track["audio_url"]).scheme == "https"
        and urlsplit(track["source_url"]).scheme == "https"
    )


def download(url, target):
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=35) as response, target.open("wb") as stream:
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("Unsafe audio redirect")
        size = 0
        while chunk := response.read(64 * 1024):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("Audio exceeds 25 MB")
            stream.write(chunk)
        if not size:
            raise ValueError("Empty audio response")


def existing():
    try:
        data = json.loads((DEST / "catalog.json").read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(entries):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DEST, delete=False) as out:
        json.dump(entries, out, ensure_ascii=False, indent=2)
        pending = Path(out.name)
    try:
        pending.replace(DEST / "catalog.json")
    finally:
        pending.unlink(missing_ok=True)


def sync(query="", limit=150):
    if os.getenv("MUSIC_CATALOG"):
        log.info("Custom MUSIC_CATALOG: skipping auto-refresh")
        return 0
    if not (os.getenv("MUSIC_PROVIDER_URL") or os.getenv("MUSIC_JAMENDO_CLIENT_ID")):
        return seed()
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        log.error("FFmpeg/ffprobe missing")
        return 0
    DEST.mkdir(parents=True, exist_ok=True)
    records = existing()
    seen = {str(r.get("provider_id")) for r in records if r.get("provider_id")
            and all((DEST / clip).is_file() for clip in r.get("clips", []))}
    count = 0
    try:
        candidates = list(provider_tracks(query, limit))
    except Exception:
        log.exception("Provider unavailable; keeping existing catalog")
        return 0
    with tempfile.TemporaryDirectory(prefix="music-sync-") as tmp:
        work = Path(tmp)
        for i, track in enumerate(candidates):
            if count >= limit:
                break
            if not allowed(track) or track["id"] in seen:
                continue
            try:
                source = work / f"{i}.audio"
                download(track["audio_url"], source)
                manifest = work / f"{i}.json"
                manifest.write_text(json.dumps([{**track, "source": str(source)}], ensure_ascii=False), encoding="utf-8")
                stage = work / f"prepared-{i}"
                build(manifest, stage)
                result = json.loads((stage / "catalog.json").read_text(encoding="utf-8"))[0]
                result.update(provider=track["provider"], provider_id=track["id"])
                for clip in result["clips"]:
                    shutil.copyfile(stage / clip, DEST / clip)
                records = [r for r in records if r.get("provider_id") != track["id"]]
                records.append(result)
                seen.add(track["id"])
                count += 1
                save(records)
                source.unlink(missing_ok=True)
                shutil.rmtree(stage, ignore_errors=True)
                log.info("Prepared %s — %s", track["artist"], track["title"])
            except Exception:
                log.warning("Skipped unavailable recording", exc_info=True)
            time.sleep(.2)
    log.info("Music refresh: %d new recordings, %d total", count, len(records))
    return count


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default="")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    limit = max(5, min(200, int(os.getenv("MUSIC_SYNC_LIMIT", "150"))))
    interval = max(900, int(os.getenv("MUSIC_SYNC_INTERVAL", "21600")))
    while True:
        try:
            sync(args.query, limit)
        except Exception:
            log.exception("Music sync failed")
        if not args.watch:
            break
        time.sleep(interval)
