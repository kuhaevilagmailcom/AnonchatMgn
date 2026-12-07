"""Build a licensed music catalog from local audio. Requires ffmpeg and ffprobe.

python scripts/build_music_catalog.py songs.json data/music
Input: list of {source,title,artist,aliases,permission_confirmed,full_track_permission}.
Source paths are relative to songs.json. No remote downloading.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

DURATIONS = (1, 3, 5, 10, 15, 30)


def build(manifest, dest):
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Expected a JSON array")
    dest.mkdir(parents=True, exist_ok=True)
    catalog = []
    for item in entries:
        if item.get("permission_confirmed") is not True:
            raise ValueError("Every track must have confirmed clip rights")
        source = (manifest.parent / item["source"]).resolve()
        if not source.is_file():
            raise ValueError(f"Local file missing: {source}")
        duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(source)], text=True))
        preview = item.get("preview_only") is True
        if preview and not 29.0 <= duration <= 31.0:
            raise ValueError(f"Expected a 30-second preview: {source}")
        if not preview and duration < 30:
            raise ValueError(f"Track must be at least 30 seconds: {source}")
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        slug = digest.hexdigest()[:24]
        full = item.get("full_track_permission") is True and not preview
        lengths = (*DURATIONS, None) if full else DURATIONS
        clips = []
        for length in lengths:
            name = f"{slug}_{length if length is not None else 'full'}.ogg"
            target = dest / name
            with tempfile.NamedTemporaryFile(dir=dest, suffix=".ogg", delete=False) as tmp:
                temporary = Path(tmp.name)
            try:
                cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source),
                       "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-map_chapters", "-1"]
                if length is not None:
                    cmd += ["-t", str(length)]
                cmd += ["-c:a", "libopus", "-b:a", "48k", "-ac", "1", str(temporary)]
                subprocess.run(cmd, check=True, timeout=60)
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
            clips.append(name)
        catalog.append({"title": item["title"], "artist": item["artist"],
                        "aliases": item.get("aliases", []), "permission_confirmed": True,
                        "full_track_permission": full, "clips": clips,
                        "credit": item.get("credit", ""), "license": item.get("license", ""),
                        "source_url": item.get("source_url", ""),
                        "release_year": item.get("release_year")})
    temporary = dest / "catalog.json.tmp"
    temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(dest / "catalog.json")
    print(f"Prepared {len(catalog)} songs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.manifest.resolve(), args.destination.resolve())
