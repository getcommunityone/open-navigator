"""Load speaker transcripts of meeting-platform videos into ``bronze.bronze_platform_meeting_caption`` (#5890).

``llm.gpu.colab_launch`` leaves one ``*.diarized.json`` per meeting. Each becomes the caption row of its meeting, in the
cue shape the site already reads (``start``, ``duration``, ``text``), with the speaker label beside it. A label is only
"SPEAKER_03": nobody is named here, and no voiceprint is kept.

A row the platform itself served is never replaced by a machine transcript.

    python -m llm.gpu.platform_transcripts --items-file items.tsv --results data/cache/gpu_runs/stockbridge [--apply]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from loguru import logger

from llm.gpu.diarize_common import output_name

UPSERT = """
INSERT INTO bronze.bronze_platform_meeting_caption AS c
    (platform, meeting_uid, caption_source, caption_url, caption_format, language, raw_text, segments, cue_count)
VALUES (%s, %s, 'whisperx', %s, 'json', %s, %s, %s::jsonb, %s)
ON CONFLICT (platform, meeting_uid) DO UPDATE SET
    caption_url = EXCLUDED.caption_url, language = EXCLUDED.language, raw_text = EXCLUDED.raw_text,
    segments = EXCLUDED.segments, cue_count = EXCLUDED.cue_count, fetched_at = now()
WHERE c.caption_source = 'whisperx'
"""


def cues(result: dict) -> list[dict]:
    """The result's segments as cues, in time order; ones with no words are dropped."""
    out = []
    for s in result.get("segments") or []:
        text = " ".join((s.get("text") or "").split())
        start, end = float(s.get("start") or 0), float(s.get("end") or 0)
        if text:
            out.append({"start": round(start, 2), "duration": round(max(0.0, end - start), 2), "text": text,
                        "speaker": s.get("speaker")})
    return sorted(out, key=lambda c: c["start"])


def caption_row(platform: str, meeting_uid: str, url: str, result: dict) -> tuple | None:
    """The bronze row, or None when the result has no words."""
    found = cues(result)
    if not found:
        return None
    # Postgres text can't hold a NUL.
    raw_text = " ".join(c["text"] for c in found).replace("\x00", "")
    segments = json.dumps(found, ensure_ascii=False).replace("\\u0000", "")
    return (platform, meeting_uid, url, result.get("language") or "en", raw_text, segments, len(found))


def read_rows(items_text: str, results: Path) -> tuple[list[tuple], int]:
    """(rows to load, meetings with no result yet)."""
    rows, missing = [], 0
    for line in items_text.splitlines():
        if not line.strip():
            continue
        url, _seconds, platform, uid = line.split("\t")
        path = results / output_name(url)
        row = caption_row(platform, uid, url, json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None
        if row:
            rows.append(row)
        else:
            missing += 1
    return rows, missing


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load speaker transcripts of platform videos into bronze (#5890).")
    p.add_argument("--items-file", type=Path, required=True)
    p.add_argument("--results", type=Path, required=True)
    p.add_argument("--apply", action="store_true", help="write to the database (default: count only)")
    a = p.parse_args(argv)
    rows, missing = read_rows(a.items_file.read_text(encoding="utf-8"), a.results)
    logger.info("{} transcripts ready, {} meetings without one", len(rows), missing)
    if not a.apply or not rows:
        return 0
    import psycopg2  # local import: the pure functions need no driver

    written = 0
    with psycopg2.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        for row in rows:
            cur.execute(UPSERT, row)
            written += cur.rowcount
    logger.success("Loaded {} transcripts ({} kept as the platform served them)", written, len(rows) - written)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
