"""Transcripts with speaker labels for meeting-platform videos that have no captions, from VidNavigator (#5890).

A platform such as CivicClerk hosts the video file and often no captions. VidNavigator reads the city's own video link,
so nothing is downloaded here: 1 credit covers 3 hours, speaker labels included. Credits are paid for, so a run needs the
owner's yes (``AGENTS.md``, "GPU and paid compute") and a cap.

    python -m scrapers.platforms.vidnavigator_transcripts --portal stockbridgega.portal.civicclerk.com \\
        --body "City Council" --cap-credits 40 --out data/cache/vidnavigator_platform/stockbridge          # what it would do
    ... --apply                                                                                            # do it

Newest meetings first. A meeting is left out when it already has captions, or when archive.org already gives us a
transcript of that town's meeting on that day. Each answer is saved to ``--out`` before it is loaded, and each job's id as
soon as it starts, so a run that stops is carried on by the same command and no meeting is paid for twice.

One row per meeting goes to ``bronze.bronze_platform_meeting_caption`` with ``caption_source`` ``vidnavigator``. Speakers
are letters (``A``, ``B``), never names, and the same letter in two meetings is not the same person. Captions the platform
itself served are never replaced.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from scrapers.discovery.survey_meeting_sources import warehouse_dsn
from scrapers.platforms.store import CAPTION_TABLE, MEETING_TABLE, _strip_nul

API = "https://api.vidnavigator.com/v1"
CAPTION_SOURCE = "vidnavigator"
KEY_ENV = "VIDNAVIGATOR_API_KEY"
AT_ONCE = 3                     # the videos come from one city's host: few at a time
POLL_SECONDS = 20
RESERVE_CREDITS = 2.0           # held back for each meeting in progress; 1 credit is 3 hours, so 6 hours
MAX_FAILURES_IN_A_ROW = 3
STOP_STATUSES = {401, 402, 403}  # key or credits: every later call would fail too

QUEUE_SQL = f"""
SELECT m.platform, m.meeting_uid, m.video_url, m.meeting_date, m.jurisdiction_id
FROM {MEETING_TABLE} m
LEFT JOIN {CAPTION_TABLE} c USING (platform, meeting_uid)
WHERE m.portal = %(portal)s AND m.video_url LIKE 'http%%' AND c.meeting_uid IS NULL
  AND (%(body)s::text IS NULL OR m.body_name = %(body)s)
  AND m.meeting_date >= %(since)s
ORDER BY m.meeting_date DESC, m.meeting_uid
"""
ARCHIVE_TABLE = "gold.meeting_internet_archive"
ARCHIVE_SQL = f"""
SELECT DISTINCT jurisdiction_id, meeting_date FROM {ARCHIVE_TABLE}
WHERE has_transcript AND jurisdiction_id = ANY(%s)
"""
UPSERT_SQL = f"""
INSERT INTO {CAPTION_TABLE} AS c
    (platform, meeting_uid, caption_source, caption_url, caption_format, language, raw_text, segments, cue_count)
VALUES (%s, %s, '{CAPTION_SOURCE}', %s, 'json', %s, %s, %s::jsonb, %s)
ON CONFLICT (platform, meeting_uid) DO UPDATE SET
    caption_url = EXCLUDED.caption_url, language = EXCLUDED.language, raw_text = EXCLUDED.raw_text,
    segments = EXCLUDED.segments, cue_count = EXCLUDED.cue_count, fetched_at = now()
WHERE c.caption_source = '{CAPTION_SOURCE}'
"""


@dataclass(frozen=True)
class Meeting:
    platform: str
    meeting_uid: str
    video_url: str
    meeting_date: Any = None
    jurisdiction_id: str | None = None

    @property
    def file_stem(self) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "_", f"{self.platform}_{self.meeting_uid}")


class Stopped(RuntimeError):
    """The run must end: a refused key, no credits left, or one failure after another."""


class Api:
    """VidNavigator's background transcription: start a job, read a job, read the credits left. The key is never logged."""

    def __init__(self, key: str, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=60)
        self._headers = {"X-API-Key": key}

    def _call(self, method: str, path: str, **kwargs: Any) -> tuple[int, dict]:
        response = self._client.request(method, f"{API}{path}", headers=self._headers, **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = {}
        if response.status_code in STOP_STATUSES:
            raise Stopped(f"VidNavigator answered {response.status_code} {body.get('error', '')}".strip())
        return response.status_code, body if isinstance(body, dict) else {}

    def credits_left(self) -> float:
        status, body = self._call("GET", "/usage")
        credits = (body.get("data") or {}).get("credits") or {}
        if status != 200 or credits.get("monthly_remaining") is None:
            raise Stopped(f"could not read the credits left (HTTP {status})")
        return float(credits["monthly_remaining"]) + float(credits.get("purchased") or 0)

    def start(self, video_url: str) -> str | None:
        """The job's id; None when too many are in progress."""
        status, body = self._call("POST", "/transcribe/async", json={"video_url": video_url, "include_speakers": True})
        if status == 429:
            return None
        task = (body.get("data") or {}).get("task_id")
        if not task:
            raise ValueError(f"HTTP {status} {body.get('error', 'no task id')}")
        return str(task)

    def read(self, task_id: str) -> tuple[str, dict]:
        """(``processing``, ``completed``, ``failed`` or ``gone``, the answer)."""
        status, body = self._call("GET", f"/transcribe/{task_id}", params={"include_usage": "true"})
        if status == 404:
            return "gone", body
        if status != 200:
            return "processing", body   # a passing error: ask again
        return str((body.get("data") or {}).get("task_status") or "processing"), body


def caption_row(meeting: Meeting, answer: dict) -> tuple | None:
    """The bronze row for a finished answer, or None when nothing was said."""
    result = (answer.get("data") or {}).get("result") or {}
    cues = []
    for s in result.get("transcript") or []:
        text = " ".join((_strip_nul(s.get("text")) or "").split())
        if text:
            start, end = float(s.get("start") or 0), float(s.get("end") or 0)
            cues.append({"start": round(start, 2), "duration": round(max(0.0, end - start), 2), "text": text,
                         "speaker": s.get("speaker")})
    if not cues:
        return None
    cues.sort(key=lambda c: c["start"])
    language = (result.get("video_info") or {}).get("selected_language") or "en"
    return (meeting.platform, meeting.meeting_uid, meeting.video_url, language, " ".join(c["text"] for c in cues),
            json.dumps(cues, ensure_ascii=False), len(cues))


def credits_used(answer: dict) -> float:
    usage = answer.get("usage") or (answer.get("data") or {}).get("usage") or {}
    return float(usage.get("total_credits") or 0)


def without_archive_copies(meetings: list[Meeting], archive_days: set[tuple[str, Any]]) -> list[Meeting]:
    """Meetings we would pay for, less those archive.org already gives us words for."""
    keep = [m for m in meetings if (m.jurisdiction_id, m.meeting_date) not in archive_days]
    if len(keep) < len(meetings):
        logger.info("{} left out: archive.org has a transcript for that town and day", len(meetings) - len(keep))
    return keep


def _save(path: Path, data: dict) -> None:
    part = path.with_name(path.name + ".partial")
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    part.replace(path)


def run(meetings: list[Meeting], api: Any, out: Path, load: Callable[[Meeting, dict], None], *, cap: float,
        sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Transcribe every meeting, at most ``AT_ONCE`` together, and stop before ``cap`` credits are passed."""
    before = api.credits_left()
    waiting, going = list(meetings), {}
    done = failed = in_a_row = 0
    stopped = None

    def finish(meeting: Meeting, answer: dict) -> None:
        nonlocal done, in_a_row
        load(meeting, answer)
        done, in_a_row = done + 1, 0
        logger.success("{} done: {:.2f} credits ({} of {})", meeting.meeting_date, credits_used(answer), done, len(meetings))

    def fail(meeting: Meeting, why: str) -> None:
        nonlocal failed, in_a_row
        failed, in_a_row = failed + 1, in_a_row + 1
        logger.error("{} failed: {}", meeting.meeting_uid, why)

    try:
        while waiting or going:
            while waiting and len(going) < AT_ONCE and not stopped:
                meeting = waiting[0]
                answer_file, task_file = out / f"{meeting.file_stem}.json", out / f"{meeting.file_stem}.task"
                if answer_file.exists():            # paid for in an earlier run
                    finish(waiting.pop(0), json.loads(answer_file.read_text(encoding="utf-8")))
                    continue
                if task_file.exists():              # started in an earlier run
                    going[waiting.pop(0)] = task_file.read_text().strip()
                    continue
                if before - api.credits_left() + RESERVE_CREDITS * (len(going) + 1) > cap:
                    if going:
                        break                       # one that finishes may free some of what is held back
                    stopped = f"the cap of {cap:g} credits"
                    break
                try:
                    task = api.start(meeting.video_url)
                except (ValueError, httpx.HTTPError) as exc:
                    fail(waiting.pop(0), f"not started: {exc}")
                    if in_a_row >= MAX_FAILURES_IN_A_ROW:
                        stopped = f"{in_a_row} failures in a row"
                    continue
                if task is None:
                    break
                task_file.write_text(task)
                going[waiting.pop(0)] = task
            if stopped and not going:
                break
            sleep(POLL_SECONDS)
            for meeting, task in list(going.items()):
                try:
                    state, answer = api.read(task)
                except httpx.HTTPError as exc:
                    logger.warning("could not ask about {}: {}", meeting.meeting_uid, type(exc).__name__)
                    continue
                if state == "processing":
                    continue
                del going[meeting]
                if state == "completed":
                    _save(out / f"{meeting.file_stem}.json", answer)
                    finish(meeting, answer)
                else:
                    detail = (answer.get("data") or {}).get("error") or answer.get("error") or ""
                    fail(meeting, f"{state} {detail}")
                (out / f"{meeting.file_stem}.task").unlink(missing_ok=True)
                if in_a_row >= MAX_FAILURES_IN_A_ROW:
                    stopped = f"{in_a_row} failures in a row"
    except Stopped as exc:
        stopped = str(exc)
    summary = {"done": done, "failed": failed, "not_started": len(waiting), "stopped": stopped}
    try:
        left = api.credits_left()
        summary |= {"credits_used": round(before - left, 2), "credits_left": round(left, 2)}
    except (Stopped, httpx.HTTPError):
        logger.warning("could not read the credits left")
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Transcribe a portal's uncaptioned videos with VidNavigator (#5890).")
    p.add_argument("--portal", required=True, help="the portal's host, as in bronze_platform_meeting")
    p.add_argument("--body", help="only this body, for example 'City Council'")
    p.add_argument("--since", default="2025-01-01")
    p.add_argument("--limit", type=int, default=0, help="at most this many meetings, newest first (default all)")
    p.add_argument("--cap-credits", type=float, required=True, help="stop before this many credits are used")
    p.add_argument("--out", type=Path, required=True, help="where each answer is kept")
    p.add_argument("--dsn", help="warehouse DSN (default: the local warehouse, never Neon)")
    p.add_argument("--apply", action="store_true", help="spend credits and write (default: list the meetings)")
    a = p.parse_args(argv)
    import psycopg2

    conn = psycopg2.connect(a.dsn or warehouse_dsn())
    with conn, conn.cursor() as cur:
        cur.execute(QUEUE_SQL, {"portal": a.portal, "body": a.body, "since": a.since})
        meetings = [Meeting(*row) for row in cur.fetchall()]
        cur.execute("SELECT to_regclass(%s)", (ARCHIVE_TABLE,))
        archive_days: set[tuple[str, Any]] = set()
        if cur.fetchone()[0]:
            cur.execute(ARCHIVE_SQL, ([m.jurisdiction_id for m in meetings if m.jurisdiction_id],))
            archive_days = set(cur.fetchall())
    meetings = without_archive_copies(meetings, archive_days)
    if a.limit:
        meetings = meetings[: a.limit]
    logger.info("{} meetings to transcribe, {} to {}", len(meetings),
                meetings[-1].meeting_date if meetings else "-", meetings[0].meeting_date if meetings else "-")
    if not a.apply or not meetings:
        return 0
    key = (os.environ.get(KEY_ENV) or "").strip()
    if not key:
        p.error(f"{KEY_ENV} is not set")
    a.out.mkdir(parents=True, exist_ok=True)

    def load(meeting: Meeting, answer: dict) -> None:
        row = caption_row(meeting, answer)
        if row is None:
            logger.warning("{}: nothing was said", meeting.meeting_uid)
            return
        with conn, conn.cursor() as cur:
            cur.execute(UPSERT_SQL, row)

    summary = run(meetings, Api(key), a.out, load, cap=a.cap_credits)
    logger.info("{}", json.dumps(summary))
    return 0 if not summary["stopped"] and not summary["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
