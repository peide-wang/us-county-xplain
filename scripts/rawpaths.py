"""Where the raw downloads live: raw/<source>/<date>/, one folder per source and download date. Files in them are never edited.

    fetch_dir(source)  the folder a fetch_* script writes to: today's date, or $RAW_DATE to pin one
    latest(source)     the folder a build_* script reads from: the newest date folder, or $RAW_DATE

So a fresh clone needs no date written into any script: fetch today, build from what is newest.
"""
import datetime, os
from pathlib import Path

RAW = Path("raw")


def fetch_dir(source: str) -> Path:
    return RAW / source / os.environ.get("RAW_DATE", datetime.date.today().isoformat())


def latest(source: str) -> Path:
    pinned = os.environ.get("RAW_DATE")
    if pinned:
        d = RAW / source / pinned
        if not d.is_dir():
            raise SystemExit(f"{d} does not exist (RAW_DATE={pinned}); fetch it first or unset RAW_DATE")
        return d
    dates = sorted(p for p in (RAW / source).glob("*") if p.is_dir()) if (RAW / source).is_dir() else []
    if not dates:
        raise SystemExit(f"no raw data in {RAW / source}/ yet: run the fetch script or follow docs/getting_the_data.md")
    return dates[-1]
