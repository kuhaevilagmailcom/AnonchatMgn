"""Refresh a searchable, authorized music provider without blocking Telegram polling."""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from scripts.build_music_catalog import build
from anonchat.music_requested import requested_tracks, track_key, key, discovery_path
from anonchat.music_categories import catalog_metadata, enrich_track, priority_order
from anonchat.yandex_catalog import find as find_yandex, download_public_preview, release_year_for_id, chart_tracks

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


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        json.dump(value, out, ensure_ascii=False)
        pending = Path(out.name)
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def discover_chart(index):
    path = discovery_path()
    try:
        if time.time() - path.stat().st_mtime < 6 * 3600:
            return
        previous = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = []
    try:
        fresh = list(chart_tracks())[:100]
    except Exception:
        log.warning("Chart unavailable; keeping existing playlists", exc_info=True)
        return
    if not fresh:
        return
    if not isinstance(previous, list):
        previous = []
    rows = {track_key(t): t for t in previous if isinstance(t, dict) and all(isinstance(t.get(k), str) for k in ('artist', 'title'))}
    for track in fresh:
        ident = json.dumps(track_key(track), ensure_ascii=False)
        old = index.get(ident, {})
        index[ident] = {**old, "match": track, "checked_at": time.time()}
        rows[track_key(track)] = {k: track[k] for k in ("artist", "title", "categories", "release_year")}
    # Preserve previously discovered songs so existing playable recordings remain eligible.
    atomic_json(path, list(rows.values()))
    atomic_json(DEST / "yandex_index.json", index)
    log.info("Chart discovery: %d current tracks, %d collected", len(fresh), len(rows))


def prioritized_targets(targets):
    tags, years = catalog_metadata(DEST)
    ready = [enrich_track(r, tags, years) for r in existing()
             if isinstance(r, dict) and isinstance(r.get("artist"), str) and isinstance(r.get("title"), str)
             and r.get("permission_confirmed") is True
             and isinstance(r.get("clips"), list) and len(r["clips"]) in (6, 7)
             and all(isinstance(c, str) and (c.startswith("file_id:") or (DEST / c).is_file()) for c in r["clips"])]
    # For unindexed curated candidates only, use the proposed era to prioritize searches,
    # never as a verified release year or to enable a playable category.
    def candidate(t):
        result = enrich_track(t, tags, years)
        if result.get("release_year") is None:
            hints = {"retro": 2010, "2013_2018": 2015, "2019_2022": 2020,
                     "2023_2024": 2023, "2025_2026": 2025}
            result["release_year"] = next((hints[c] for c in result["categories"] if c in hints), None)
        return result
    targets = sorted(targets, key=lambda t: 0 if set(t.get("categories", [])) & {"curated_hits", "live_chart"} else 1)
    return priority_order([candidate(t) for t in targets], ready)


def index_yandex(query="", limit=25):
    DEST.mkdir(parents=True, exist_ok=True)
    index_path = DEST / "yandex_index.json"
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
        if not isinstance(index, dict):
            index = {}
    except (OSError, ValueError):
        index = {}
    if not query:
        discover_chart(index)
    def needs_index(target):
        entry = index.get(json.dumps(track_key(target), ensure_ascii=False), {})
        match = entry.get("match")
        if match:
            return "release_year" not in match
        return time.time() - entry.get("checked_at", 0) >= 86400
    targets = [t for t in requested_tracks() if needs_index(t)]
    if query:
        targets = [t for t in targets if key(query) in key(t["artist"] + " " + t["title"])]
    targets = prioritized_targets(targets)
    scanned = 0
    for target in targets:
        ident = json.dumps(track_key(target), ensure_ascii=False)
        old = index.get(ident, {})
        previous_match = old.get("match")
        if previous_match and "release_year" in previous_match:
            continue
        if not previous_match and time.time() - old.get("checked_at", 0) < 86400:
            continue
        if scanned >= limit:
            break
        try:
            if previous_match:
                # Enrich already indexed recordings without downloading any audio again.
                match = {**previous_match, "release_year": release_year_for_id(previous_match["yandex_id"])}
            else:
                match = find_yandex(target["artist"], target["title"])
        except Exception:
            log.warning("Yandex search unavailable; will retry next cycle", exc_info=True)
            break
        index[ident] = {"match": match, "checked_at": time.time()}
        pending = index_path.with_suffix(".tmp")
        pending.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        pending.replace(index_path)
        scanned += 1
        time.sleep(.5)
    log.info("Yandex catalog: %d found, %d checked", sum(bool(v.get("match")) for v in index.values()), len(index))


def sync_yandex_previews(query="", limit=25):
    """Prepare public previews only, based on the operator's stated authorization."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        log.error("FFmpeg/ffprobe missing; cannot prepare previews")
        return 0
    try:
        index = json.loads((DEST / "yandex_index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    if not isinstance(index, dict):
        return 0
    records = existing()
    ready = {track_key(r) for r in records
             if isinstance(r, dict) and isinstance(r.get("artist"), str)
             and isinstance(r.get("title"), str) and r.get("permission_confirmed") is True
             and isinstance(r.get("clips"), list) and len(r["clips"]) in (6, 7)
             and all(isinstance(c, str) and (c.startswith("file_id:") or (DEST / c).is_file())
                     for c in r["clips"])}
    count = attempted = 0
    with tempfile.TemporaryDirectory(prefix="yandex-previews-") as tmp:
        work = Path(tmp)
        indexed = {track_key(entry["match"]): (ident, entry) for ident, entry in index.items()
                   if isinstance(entry, dict) and isinstance(entry.get("match"), dict)
                   and isinstance(entry["match"].get("artist"), str) and isinstance(entry["match"].get("title"), str)}
        eligible = [entry["match"] for _, entry in indexed.values()
                    if track_key(entry["match"]) not in ready
                    and time.time() - entry.get("preview_failed_at", 0) >= 86400
                    and (not query or key(query) in key(entry["match"]["artist"] + " " + entry["match"]["title"]))]
        ordered = prioritized_targets(eligible)
        for target in ordered:
            ident, entry = indexed[track_key(target)]
            track = entry.get("match")
            if not track or track_key(track) in ready:
                continue
            if query and key(query) not in key(track["artist"] + " " + track["title"]):
                continue
            if time.time() - entry.get("preview_failed_at", 0) < 86400:
                continue
            if attempted >= limit:
                break
            attempted += 1
            source = work / f"{attempted}.mp3"
            stage = work / f"prepared-{attempted}"
            try:
                download_public_preview(track["yandex_id"], source)
                duration = float(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(source)],
                    text=True, timeout=15))
                # Reject full-length audio and unavailable/short previews.
                if not 29.0 <= duration <= 31.0:
                    raise ValueError(f"Not a 30-second preview: {duration}")
                manifest = work / "one.json"
                manifest.write_text(json.dumps([{
                    **track, "source": str(source), "permission_confirmed": True,
                    "full_track_permission": False, "preview_only": True,
                    "credit": track["artist"],
                    "license": "Превью Яндекс Музыки; разрешение заявлено владельцем проекта",
                }], ensure_ascii=False), encoding="utf-8")
                build(manifest, stage)
                result = json.loads((stage / "catalog.json").read_text(encoding="utf-8"))[0]
                result.update(provider="yandex_preview", provider_id="yandex:" + track["yandex_id"])
                for clip in result["clips"]:
                    shutil.copyfile(stage / clip, DEST / clip)
                records = [r for r in records if track_key(r) != track_key(track)]
                records.append(result)
                save(records)
                ready.add(track_key(track))
                count += 1
                entry.pop("preview_failed_at", None)
                log.info("Preview ready: %s — %s", track["artist"], track["title"])
            except Exception:
                entry["preview_failed_at"] = time.time()
                log.warning("Preview unavailable for %s — %s", track["artist"], track["title"], exc_info=True)
            finally:
                source.unlink(missing_ok=True)
                shutil.rmtree(stage, ignore_errors=True)
            pending = DEST / "yandex_index.tmp"
            pending.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
            pending.replace(DEST / "yandex_index.json")
            time.sleep(.5)
    log.info("Yandex previews: %d new; %d playable requested tracks", count, len(ready))
    return count


def sync(query="", limit=150):
    if os.getenv("MUSIC_CATALOG"):
        log.info("Custom MUSIC_CATALOG: skipping auto-refresh")
        return 0
    # Search and anonymous preview import can be disabled independently.
    yandex_count = 0
    if os.getenv("MUSIC_YANDEX_SEARCH", "true").lower() in {"1", "true", "yes"}:
        index_yandex(query, limit)
        if os.getenv("MUSIC_YANDEX_PREVIEWS", "true").lower() in {"1", "true", "yes"}:
            yandex_count = sync_yandex_previews(query, limit)
    if not (os.getenv("MUSIC_PROVIDER_URL") or os.getenv("MUSIC_JAMENDO_CLIENT_ID")):
        return yandex_count
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        log.error("FFmpeg/ffprobe missing")
        return 0
    DEST.mkdir(parents=True, exist_ok=True)
    records = existing()
    seen = {str(r.get("provider_id")) for r in records if r.get("provider_id")
            and all((DEST / clip).is_file() for clip in r.get("clips", []))}
    count = 0
    wanted = requested_tracks()
    if query:
        needle = key(query)
        wanted = [t for t in wanted if needle in key(t["artist"] + " " + t["title"])]
    if not wanted:
        log.info("No requested tracks match query")
        return 0
    wanted_keys = {track_key(t) for t in wanted}
    ready_keys = {track_key(r) for r in records
                  if isinstance(r, dict) and r.get("permission_confirmed") is True
                  and isinstance(r.get("artist"), str) and isinstance(r.get("title"), str)
                  and isinstance(r.get("clips"), list) and len(r["clips"]) in (6, 7)
                  and all(isinstance(clip, str) and ((clip.startswith("file_id:") and len(clip) > 8)
                          or (DEST / clip).is_file()) for clip in r["clips"])}
    cursor_path = DEST / "requested_cursor.txt"
    try:
        start = int(cursor_path.read_text()) % len(wanted) if not query else 0
    except (OSError, ValueError):
        start = 0
    ordered = wanted[start:] + wanted[:start]
    candidates = []
    attempted = 0
    scanned = 0
    for target in ordered:
        scanned += 1
        if track_key(target) in ready_keys:
            continue
        if attempted >= limit:
            scanned -= 1
            break
        attempted += 1
        try:
            for candidate in provider_tracks(target["artist"] + " " + target["title"], 20):
                if allowed(candidate) and track_key(candidate) == track_key(target):
                    candidates.append({**candidate, "artist": target["artist"],
                                       "title": target["title"]})
                    break
        except Exception:
            log.exception("Provider search failed for %s", target["title"])
            break
        time.sleep(.3)
    if not query:
        cursor_path.write_text(str((start + scanned) % len(wanted)), encoding="utf-8")
    log.info("Requested playlist: %d/%d ready; %d searches, %d matches",
             len(ready_keys & wanted_keys), len(wanted_keys), attempted, len(candidates))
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
    return count + yandex_count


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default="")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    limit = max(5, min(200, int(os.getenv("MUSIC_SYNC_LIMIT", "25"))))
    interval = max(900, int(os.getenv("MUSIC_SYNC_INTERVAL", "900")))
    while True:
        try:
            sync(args.query, limit)
        except Exception:
            log.exception("Music sync failed")
        if not args.watch:
            break
        time.sleep(interval)
