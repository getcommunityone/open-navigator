"""Download the LocalView meeting dataset from Harvard Dataverse (#1623).

Public dataset doi:10.7910/DVN/NJTBEM. Files land in data/cache/localview/, where ingestion.localview.events reads them.
Identifies as open-navigator, asks for each file's original format (so parquet stays parquet), and skips files already
present with the expected size.

    python -m ingestion.localview.download --dry-run
    python -m ingestion.localview.download
"""
from __future__ import annotations

import argparse
import fnmatch
from pathlib import Path

import httpx
from loguru import logger

from core_lib.paths import repo_root
from core_lib.http import USER_AGENT as SHARED_USER_AGENT

DOI = "doi:10.7910/DVN/NJTBEM"
BASE = "https://dataverse.harvard.edu"
UA = SHARED_USER_AGENT  # the one open-navigator identity (#3561)


def list_files(client: httpx.Client) -> list[dict]:
    r = client.get("/api/datasets/:persistentId/", params={"persistentId": DOI})
    r.raise_for_status()
    out = []
    for f in r.json()["data"]["latestVersion"]["files"]:
        df = f["dataFile"]
        out.append({"id": int(df["id"]),
                    "name": df.get("originalFileName") or df["filename"],
                    "size": int(df.get("originalFileSize") or df.get("filesize") or 0)})
    return out


class DownloadSizeError(RuntimeError):
    """A downloaded body did not match the size Dataverse declared (or came back empty)."""


def _already_present(target: Path, size: int) -> bool:
    """A known size (> 0) must match exactly; an unknown size (<= 0) only needs a non-empty file."""
    if not target.exists():
        return False
    got = target.stat().st_size
    return got == size if size > 0 else got > 0


def download(client: httpx.Client, files: list[dict], dest: Path, *, dry_run: bool) -> dict:
    done = skipped = 0
    for f in files:
        target = dest / f["name"]
        if _already_present(target, f["size"]):
            skipped += 1
            continue
        logger.info("{} {} ({:,} bytes)", "would fetch" if dry_run else "fetch", f["name"], f["size"])
        if dry_run:
            continue
        dest.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(target.suffix + ".part")
        ok = False
        try:
            with client.stream("GET", f"/api/access/datafile/{f['id']}", params={"format": "original"}) as r:
                r.raise_for_status()
                with part.open("wb") as fh:
                    for chunk in r.iter_bytes(1 << 20):
                        fh.write(chunk)
            got = part.stat().st_size
            if got == 0 or (f["size"] > 0 and got != f["size"]):
                raise DownloadSizeError(f"{f['name']}: got {got:,} bytes, expected {f['size']:,}")
            part.replace(target)
            ok = True
        finally:
            if not ok and part.exists():
                part.unlink()
        done += 1
    return {"downloaded": done, "skipped": skipped}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dest", type=Path, default=repo_root(__file__) / "data" / "cache" / "localview")
    ap.add_argument("--pattern", default="meetings.*.parquet")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with httpx.Client(base_url=BASE, headers={"User-Agent": UA}, timeout=120, follow_redirects=True) as c:
        files = [f for f in list_files(c) if fnmatch.fnmatch(f["name"], a.pattern)]
        if not files:
            logger.error("no files in {} match {}", DOI, a.pattern)
            return 1
        res = download(c, files, a.dest, dry_run=a.dry_run)
    logger.success("LocalView: {downloaded} downloaded, {skipped} already present", **res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
