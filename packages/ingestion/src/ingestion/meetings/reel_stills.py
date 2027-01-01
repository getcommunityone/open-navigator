"""One still frame per Reels clip whose recording has no picture of its own (#6055).

YouTube and archive.org each serve a still for a recording. A video file on a city's own meeting portal (Stockbridge,
Georgia's, on CivicClerk) has none, so those cards were plain green. This takes one frame, a few seconds into the clip.

It fetches as ``ingestion.meetings.thumbnails`` does (AGENTS.md "Scraping", public meeting platforms): named as
open-navigator, one file at a time with a pause between, and only the seconds one frame needs. A 401, 403, 429, login page
or bot check stops the whole run. The black bars some portals put around the picture are cut off.

Each frame is a row of ``bronze.bronze_reel_still`` (``jpeg`` null when the file gave none; asked for again after 30 days).
``public.reel_still`` (dbt) serves it by clip, and ``hosting.platform_nightly`` runs this each night.

    python -m ingestion.meetings.reel_stills --dry-run
    python -m ingestion.meetings.reel_stills --limit 20
"""

from __future__ import annotations

import argparse
import io
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger
from PIL import Image

from ingestion.meetings.thumbnails import (
    DEFAULT_DELAY_SECONDS,
    Fetch,
    Runner,
    Skip,
    StopFetch,
    _run,
    check_url,
    ffmpeg_command,
    http_probe,
)

#: Wide enough for a phone's full-screen card once the black bars are gone.
STILL_WIDTH = 960
#: A few seconds in, so the frame isn't the cut before the clip's first words.
SECONDS_IN = 3
DEFAULT_LIMIT = 20
RETRY_DAYS = 30
#: 0 to 255: brighter than this is picture, not a black bar.
DARK = 32
#: A row or column is picture when at least this share of it is brighter than ``DARK``.
PICTURE_SHARE = 0.04

# Kept in step with dbt_project/macros/ensure_reel_still_table.sql.
DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_reel_still (
    media_url     text        NOT NULL,
    start_seconds numeric     NOT NULL,
    jpeg          bytea,
    width         integer,
    height        integer,
    fetched_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (media_url, start_seconds)
);
"""

WAITING_SQL = r"""
SELECT r.media_url, coalesce(r.clip_start_seconds, r.window_start_seconds) AS start_seconds
FROM public.reel r
WHERE r.player = 'file'
  AND r.media_url ~ '^https?://'
  AND r.media_url !~* '^https?://([a-z0-9-]+\.)*archive\.org/'
  AND NOT EXISTS (
      SELECT 1 FROM bronze.bronze_reel_still s
      WHERE s.media_url = r.media_url
        AND s.start_seconds = coalesce(r.clip_start_seconds, r.window_start_seconds)
        AND (s.jpeg IS NOT NULL OR s.fetched_at > now() - make_interval(days => %(retry_days)s))
  )
GROUP BY 1, 2
ORDER BY max(r.meeting_date) DESC NULLS LAST, 1, 2
"""

SAVE_SQL = """
INSERT INTO bronze.bronze_reel_still (media_url, start_seconds, jpeg, width, height, fetched_at)
VALUES (%(media_url)s, %(start_seconds)s, %(jpeg)s, %(width)s, %(height)s, now())
ON CONFLICT (media_url, start_seconds) DO UPDATE SET
    jpeg = coalesce(EXCLUDED.jpeg, bronze_reel_still.jpeg), width = coalesce(EXCLUDED.width, bronze_reel_still.width),
    height = coalesce(EXCLUDED.height, bronze_reel_still.height), fetched_at = now()
"""


@dataclass(frozen=True)
class Still:
    jpeg: bytes
    width: int
    height: int


def _picture_span(line: Image.Image) -> tuple[int, int] | None:
    """First and last-plus-one place along a one-pixel-thick line of brightness shares that is picture."""
    bright = [i for i, share in enumerate(line.tobytes()) if share >= PICTURE_SHARE * 255]
    return (bright[0], bright[-1] + 1) if bright else None


def cut_black_bars(picture: Image.Image) -> Image.Image:
    """The picture without the black around it. Skip when nothing is left: a black frame is no still."""
    mask = picture.convert("L").point(lambda p: 255 if p > DARK else 0)
    across = _picture_span(mask.resize((mask.width, 1), Image.Resampling.BOX))
    down = _picture_span(mask.resize((1, mask.height), Image.Resampling.BOX))
    if across is None or down is None:
        raise Skip("the frame is black")
    (left, right), (top, bottom) = across, down
    if (right - left) < picture.width * 0.3 or (bottom - top) < picture.height * 0.3:
        raise Skip("the frame is nearly all black")
    cut = picture.crop((left, top, right, bottom))
    # A portal can lay a second, small camera at the side under a black corner: the main view is what reaches the top.
    top_part = mask.crop((left, top, right, top + max(1, cut.height // 4)))
    main = _picture_span(top_part.resize((cut.width, 1), Image.Resampling.BOX))
    if main and (main[1] - main[0]) >= cut.width * 0.5:
        cut = cut.crop((main[0], 0, main[1], cut.height))
    return cut


def take_still(
    url: str, start_seconds: float, *, fetch: Fetch = http_probe, run: Runner = _run
) -> Still:
    """One frame from the file. Raises StopFetch on a refusal and Skip when the file gives no usable frame."""
    check_url(url, fetch)
    with tempfile.TemporaryDirectory(prefix="reel-still-") as folder:
        out = Path(folder) / "frame.jpg"
        code = run(ffmpeg_command(url, out, int(start_seconds) + SECONDS_IN, width=STILL_WIDTH))
        if code != 0 or not out.exists() or out.stat().st_size == 0:
            raise Skip("ffmpeg gave no frame")
        with Image.open(out) as frame:
            picture = cut_black_bars(frame.convert("RGB"))
    jpeg = io.BytesIO()
    picture.save(jpeg, "JPEG", quality=82, optimize=True)
    return Still(jpeg.getvalue(), picture.width, picture.height)


def take_all(
    clips: Sequence[tuple[str, Any]],
    save: Callable[[str, Any, Still | None], None],
    *,
    fetch: Fetch = http_probe,
    run: Runner = _run,
    sleep: Callable[[float], None] = time.sleep,
    delay_seconds: float = DEFAULT_DELAY_SECONDS,
) -> dict[str, int]:
    """One file at a time with a pause between; each answer is saved as it comes. The first refusal ends the run."""
    counts = {"taken": 0, "none": 0, "stopped": 0}
    for i, (url, start) in enumerate(clips):
        if i:
            sleep(delay_seconds)
        try:
            still = take_still(url, float(start), fetch=fetch, run=run)
        except StopFetch as e:
            logger.error("{}", e)
            counts["stopped"] = 1
            break
        except Skip as e:
            logger.warning("No still for {} at {}s: {}", url, start, e)
            save(url, start, None)
            counts["none"] += 1
            continue
        save(url, start, still)
        counts["taken"] += 1
    logger.success("Reel stills: {}", counts)
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="most frames to take in this run")
    ap.add_argument("--delay", type=float, default=DEFAULT_DELAY_SECONDS, help="seconds between files")
    ap.add_argument("--dry-run", action="store_true", help="count the clips waiting for a picture; fetch nothing")
    ns = ap.parse_args(argv)

    from dotenv import load_dotenv

    from ingestion.meeting_lookup.store import connect

    load_dotenv()
    with connect() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        conn.commit()
        cur.execute(WAITING_SQL, {"retry_days": RETRY_DAYS})
        waiting = cur.fetchall()
        conn.commit()  # no transaction is held open while a file is read
        logger.info("{} clips wait for a picture", len(waiting))
        if ns.dry_run:
            return 0

        def save(url: str, start: Any, still: Still | None) -> None:
            cur.execute(
                SAVE_SQL,
                {
                    "media_url": url,
                    "start_seconds": start,
                    "jpeg": still and still.jpeg,
                    "width": still and still.width,
                    "height": still and still.height,
                },
            )
            conn.commit()

        counts = take_all(waiting[: ns.limit], save, delay_seconds=ns.delay)
    return 2 if counts["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
