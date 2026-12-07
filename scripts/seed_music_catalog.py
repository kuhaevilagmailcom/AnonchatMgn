"""Download the reviewed, open-license starter recordings once per data volume."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from scripts.build_music_catalog import build

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets/music/starter.json"
DEST = Path("data/music").resolve()
MAX_BYTES = 25 * 1024 * 1024
log = logging.getLogger("music-seed")


def download(file: str, target: Path) -> None:
    name = file.replace(" ", "_")
    digest = hashlib.md5(name.encode("utf-8"), usedforsecurity=False).hexdigest()
    url = f"https://upload.wikimedia.org/wikipedia/commons/{digest[0]}/{digest[:2]}/{quote(name)}"
    req = Request(url, headers={"User-Agent": "AnonchatMgn-MusicGame/1.0 (https://github.com/kuhaevilagmailcom/AnonchatMgn)"})
    with urlopen(req, timeout=25) as response, target.open("wb") as stream:
        size = 0
        while chunk := response.read(64 * 1024):
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("Recording exceeds size limit")
            stream.write(chunk)
        if not size:
            raise ValueError("Empty recording")


def seed() -> int:
    if os.getenv("MUSIC_CATALOG") or (DEST / "catalog.json").exists():
        log.info("Existing or custom music catalog: skipped seed")
        return 0
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        log.warning("Music starter requires ffmpeg and ffprobe")
        return 0
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    DEST.mkdir(parents=True, exist_ok=True)
    ready = []
    with tempfile.TemporaryDirectory(prefix="anon-music-") as tmp:
        work = Path(tmp)
        for i, entry in enumerate(entries):
            source = work / (f"{i}" + Path(entry["file"]).suffix)
            try:
                download(entry["file"], source)
                manifest = work / f"{i}.json"
                manifest.write_text(json.dumps([{**entry, "source": str(source)}], ensure_ascii=False), encoding="utf-8")
                stage = work / f"prepared-{i}"
                build(manifest, stage)
                result = json.loads((stage / "catalog.json").read_text(encoding="utf-8"))[0]
                for clip in result["clips"]:
                    shutil.copyfile(stage / clip, DEST / clip)
                ready.append(result)
                log.info("Prepared: %s", entry["title"])
            except Exception:
                log.warning("Skipping unavailable track: %s", entry["title"], exc_info=True)
            time.sleep(.2)
        if len(ready) < 5:
            log.error("Only %d usable tracks; need five. Seed can retry next restart.", len(ready))
            return len(ready)
        if not (DEST / "catalog.json").exists():
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DEST, delete=False) as out:
                json.dump(ready, out, ensure_ascii=False, indent=2)
                pending = Path(out.name)
            try:
                # Create without replacing a concurrently uploaded custom catalog.
                os.link(pending, DEST / "catalog.json")
            except FileExistsError:
                pass
            finally:
                pending.unlink(missing_ok=True)
    log.info("Starter catalog ready: %d recordings", len(ready))
    return len(ready)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed()
