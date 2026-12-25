"""The daily Gemini audio pass (Pass 1) on the free keys' quota (#3973).

Free quota resets at midnight Pacific and is lost if unused, so one run a day (00:30 America/Los_Angeles) reads
unread 2026 meetings one at a time: each free key until its quota is used, then the next (owner, 2026-12-16), never
two keys at once. The pure pieces here are unit-tested with fakes:

* :func:`select_free_keys` - only keys tagged ``free`` (``GEMINI_KEY_TIER_n=free``) and not set aside. An untagged
  key counts as paid (``keys.py``) and is never selected.
* :func:`classify_outcome` - the 402 rule. A 402 (prepayment credits depleted) sets that key aside and the meeting
  goes back to the queue for another free key; it is neither a quota stop nor a meeting failure.
* :class:`WorkerState` - a key stops on its daily quota or a 402, and the next key starts. After
  :data:`MAX_CONSECUTIVE_FAILURES` failures in a row the run pauses :data:`PAUSE_SECONDS` (15 minutes) and goes on
  with the same key (owner, 2026-12-15): Google answers "unavailable" for long spells at night, and stopping then
  would end the run.
* :func:`run_keys` - one meeting at a time, one key after another. A meeting that fails ``unavailable`` (or runs out
  of time) goes back to the end of the queue, :data:`MAX_TRIES` tries in all; a refused meeting is not tried again in
  the run.
* :func:`run_with_time_limit` - each meeting runs in its own process, ended after :data:`IDLE_LIMIT_SECONDS` with no
  file saved (a live call saves its state every 10 seconds), and after :func:`time_limit_seconds` in any case. On
  2026-12-22 two frozen calls held the run for 17 hours, each for its meeting's whole length (#5214).
* :func:`wait_online` - no meeting starts until Gemini's host answers, so an outage uses up no tries (#5214).
* A meeting Google refuses to read (:data:`BLOCKED`: copyright, no permission) causes no pause until
  :data:`MAX_CONSECUTIVE_BLOCKED` in a row. It is tried again at the back of the queue, and :func:`drop_refused`
  leaves it out once the same part has been refused :data:`MAX_REFUSALS` times (#5214).
* :func:`order_meetings` - data-center meetings first, public-comment wording ahead of the rest of them, then the
  side-or-vote score, highest first.

The run never uses a paid key, never imports Claude, and logs only key names. Each call is billed 0 on a free-tier
key (``failures.billed_usd``).

    python -m llm.gemini.free_daily --dry-run --meetings meetings.json
    python -m llm.gemini.free_daily --meetings meetings.json
"""

from __future__ import annotations

import argparse
import fcntl
import json
import multiprocessing
import sys
import time
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from loguru import logger

from llm.gemini import keys as key_state

MAX_CONSECUTIVE_FAILURES = 3
#: The pause after three failures in a row, before the run goes on (owner, 2026-12-15).
PAUSE_SECONDS = 15 * 60
#: Tries for one meeting in one run when it fails ``unavailable`` or runs out of time.
MAX_TRIES = 3
#: The shortest time limit for one meeting; a meeting longer than this gets its own length.
MIN_TIME_LIMIT_SECONDS = 45 * 60
#: A meeting whose process saves nothing for this long is ended (#5214). The longest wait inside a read is 90 seconds.
IDLE_LIMIT_SECONDS = 10 * 60
#: Refused meetings in a row before the run pauses: that many together point at the key, not the videos (#5214).
MAX_CONSECUTIVE_BLOCKED = 10
#: Refusals of the same part of a video before its meeting is left out. On 2026-12-23 the saved replies showed no
#: permission refusal that ever succeeded later, and about a fifth of the copyright ones did, nearly all by the third try.
MAX_REFUSALS = 3
#: Seconds between two looks at a connection that is down.
OFFLINE_WAIT_SECONDS = 60
GEMINI_HOST = "generativelanguage.googleapis.com"
#: Outcomes of one meeting on one key.
OK = "ok"
QUOTA = "quota"  # the key's daily quota is used: the meeting goes back and the next key starts
CREDIT = "credit"  # HTTP 402: the key is set aside and named, the meeting goes to another free key
FAILED = "failed"  # the meeting was refused: not tried again this run; counts toward three in a row
UNAVAILABLE = "unavailable"  # Google unavailable, a crash or the time limit: back of the queue, MAX_TRIES in all
BLOCKED = "blocked"  # Google refused this video's content: back of the queue, no pause (#5214)


def select_free_keys(
    refs: Iterable[key_state.KeyRef] | None = None,
    *,
    aside: Iterable[str] | None = None,
) -> list[key_state.KeyRef]:
    """Keys tagged free and not set aside, in number order. Paid and untagged keys are left out."""
    refs = list(key_state.ordered_keys() if refs is None else refs)
    skip = set(key_state.set_aside() if aside is None else aside)
    return [r for r in refs if r.tier == "free" and r.name not in skip]


def classify_outcome(status: int | None, body: str) -> str:
    """What a failed call means: ``credit`` (402, key set aside), ``quota`` (daily, the next key starts), ``unavailable``
    (a server transient, tried again later in the run) or ``failed`` (refused)."""
    kind = key_state.classify_failure(status, body)
    if kind == key_state.REASON_CREDIT:
        return CREDIT
    if kind == key_state.REASON_DAILY:
        return QUOTA
    from llm.gemini import failures as fail

    if fail.classify_http(status, body) == fail.UNAVAILABLE:
        return UNAVAILABLE
    return FAILED


@dataclass
class WorkerState:
    """One key's rules. ``record`` returns True while the key may go on.

    Only the daily quota and a 402 stop a key. The third failure in a row sets ``pause_due``: the run pauses
    :data:`PAUSE_SECONDS`, the count starts again, and the run goes on with the same key."""

    key: str
    consecutive_failures: int = 0
    consecutive_blocked: int = 0
    stopped_because: str | None = None
    pause_due: bool = False
    pauses: int = 0

    def record(self, outcome: str) -> bool:
        self.pause_due = False
        if outcome == OK:
            self.consecutive_failures = self.consecutive_blocked = 0
        elif outcome == BLOCKED:
            self.consecutive_blocked += 1
            if self.consecutive_blocked >= MAX_CONSECUTIVE_BLOCKED:
                self.consecutive_blocked = 0
                self.pause_due = True
                self.pauses += 1
        elif outcome == QUOTA:
            self.stopped_because = "daily quota used"
        elif outcome == CREDIT:
            self.stopped_because = "HTTP 402 (no credit): key set aside"
        else:
            self.consecutive_failures += 1
            if self.consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                self.consecutive_failures = 0
                self.pause_due = True
                self.pauses += 1
        return self.stopped_because is None


def _text(row: dict[str, Any]) -> str:
    return " ".join(
        str(row.get(k) or "") for k in ("topics", "topic", "title", "body")
    ).lower()


def is_data_center(row: dict[str, Any]) -> bool:
    return bool(row.get("data_center")) or "data center" in _text(row).replace("_", " ")


def has_public_comment(row: dict[str, Any]) -> bool:
    if "public_comment" in row:
        return bool(row["public_comment"])
    return "public comment" in _text(row)


def order_meetings(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Data-center meetings first, those with public-comment wording ahead of the rest, then by score (high first).

    Meetings that are not data-center follow, ordered by score. Ties keep newest date first, then video id."""
    items = sorted(rows, key=lambda m: str(m.get("video_id") or ""))
    items.sort(key=lambda m: str(m.get("date") or "")[:10], reverse=True)
    items.sort(key=lambda m: -float(m.get("score") or 0))
    items.sort(
        key=lambda m: (
            not is_data_center(m),
            not (is_data_center(m) and has_public_comment(m)),
        )
    )
    return items


def drop_transcribed(
    rows: Iterable[dict[str, Any]], audio_root: Path | None = None
) -> list[dict[str, Any]]:
    """Leave out meetings that already have a finished Pass 1 transcript (``transcribe-*.txt``).

    The nightly timer reads the same meeting list every day, so without this a day would start on meetings read the
    day before. A meeting with only some slices saved stays in: ``run_transcribe`` reuses the finished slices."""
    if audio_root is None:
        from llm.gemini import audio_extract as ae

        audio_root = ae._audio_root()
    out = []
    for m in rows:
        vid = str(m.get("video_id") or "")
        folder = audio_root / vid
        if vid and folder.is_dir() and any(folder.glob("transcribe-*.txt")):
            continue
        out.append(m)
    return out


def refusals(folder: Path) -> int:
    """The most times Google refused one part of this meeting that was never read, from its saved ``-ended.json``.

    A server error, a quota stop or a reply cut off at its length limit is not a refusal."""
    from llm.gemini import failures as fail

    counts: dict[str, int] = {}
    for path in folder.glob("transcribe-*-ended.json"):
        part = path.name.removeprefix("transcribe-").removesuffix("-ended.json").split("-", 2)[-1]
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if fail.classify_ended(state) == fail.REFUSED:
            counts[part] = counts.get(part, 0) + 1
    return max(
        (n for part, n in counts.items() if not any(folder.glob(f"transcribe-*-{part}-raw.json"))),
        default=0,
    )


def drop_refused(
    rows: Iterable[dict[str, Any]], audio_root: Path | None = None
) -> list[dict[str, Any]]:
    """Leave out meetings with a part Google has refused :data:`MAX_REFUSALS` times (#5214)."""
    if audio_root is None:
        from llm.gemini import audio_extract as ae

        audio_root = ae._audio_root()
    return [
        m
        for m in rows
        if refusals(audio_root / str(m.get("video_id") or "-")) < MAX_REFUSALS
    ]


RunOne = Callable[[key_state.KeyRef, dict[str, Any]], str]


def run_keys(
    keys: Sequence[key_state.KeyRef],
    meetings: Sequence[dict[str, Any]],
    run_one: RunOne,
    *,
    sleep: Callable[[float], None] = time.sleep,
    pause_seconds: float = PAUSE_SECONDS,
    aside_reason: Callable[[str], str | None] = lambda name: None,
    before_each: Callable[[], None] = lambda: None,
) -> dict[str, Any]:
    """Read the meetings in order, one at a time, using up each key before the next one starts.

    A 402 or the daily quota puts the meeting back at the front, so the next key reads it first (with no key left, it
    waits for tomorrow's run). An ``unavailable`` meeting goes to the back of the queue until it has had
    :data:`MAX_TRIES` tries; a refused one is not tried again. Three failures in a row pause the run
    ``pause_seconds``; it then goes on with the same key. A ``blocked`` meeting is queued again like an
    ``unavailable`` one, but only :data:`MAX_CONSECUTIVE_BLOCKED` in a row pause the run. ``before_each`` runs before
    every meeting (:func:`wait_online`).

    ``run_transcribe`` moves to the next free key itself when one runs out partway through a meeting. That meeting is
    done, not read again; ``aside_reason`` (why a key is set aside now, if it is) then moves this loop on as well."""
    if any(k.tier != "free" for k in keys):
        raise ValueError("free_daily refuses to start with a key that is not free")
    todo: deque[dict[str, Any]] = deque(meetings)
    tries: dict[int, int] = {}
    report: dict[str, Any] = {
        "done": [],
        "failed": [],
        "gave_up": [],
        "set_aside": [],
        "stopped": {},
        "pauses": {},
    }
    for ref in keys:
        if not todo:
            break
        logger.info("Using {}", ref.name)
        state = WorkerState(ref.name)
        while todo:
            before_each()
            m = todo.popleft()
            try:
                outcome = run_one(ref, m)
            except Exception as err:  # noqa: BLE001 - one meeting's crash must not end the run
                logger.warning(
                    "{} crashed on {}: {}",
                    ref.name,
                    m.get("video_id"),
                    type(err).__name__,
                )
                outcome = UNAVAILABLE
            if outcome == OK:
                report["done"].append(m.get("video_id"))
            elif outcome in (CREDIT, QUOTA):
                todo.appendleft(m)  # the next key (or tomorrow's run) reads it first
                if outcome == CREDIT:
                    report["set_aside"].append(ref.name)
                    logger.warning("{} answered 402: set aside", ref.name)
            elif outcome in (UNAVAILABLE, BLOCKED):
                n = tries[id(m)] = tries.get(id(m), 0) + 1
                if n < MAX_TRIES:
                    todo.append(m)  # back of the queue: tried again later in the run
                else:
                    report["gave_up"].append(m.get("video_id"))
            else:
                report["failed"].append(m.get("video_id"))
            if outcome == OK:
                reason = aside_reason(
                    ref.name
                )  # ran out partway; the meeting was finished on the next key
                if reason == key_state.REASON_CREDIT:
                    report["set_aside"].append(ref.name)
                if reason:
                    outcome = CREDIT if reason == key_state.REASON_CREDIT else QUOTA
            if not state.record(outcome):
                report["stopped"][ref.name] = state.stopped_because
                break
            if state.pause_due and todo:
                report["pauses"][ref.name] = state.pauses
                logger.warning(
                    "{}: {} in a row; pausing {:.0f} min, then going on",
                    ref.name,
                    f"{MAX_CONSECUTIVE_BLOCKED} refusals"
                    if outcome == BLOCKED
                    else f"{MAX_CONSECUTIVE_FAILURES} failures",
                    pause_seconds / 60,
                )
                sleep(pause_seconds)
    report["left"] = len(todo)
    return report


def time_limit_seconds(m: dict[str, Any]) -> float:
    """45 minutes, or the meeting's own length if longer."""
    try:
        minutes = float(m.get("minutes") or 0)
    except (TypeError, ValueError):
        minutes = 0.0
    return max(float(MIN_TIME_LIMIT_SECONDS), minutes * 60)


def _child(conn: Any, target: Callable[..., Any], args: tuple[Any, ...]) -> None:
    try:
        conn.send(("ok", target(*args)))
    except BaseException as err:  # noqa: BLE001 - reported to the parent as a crash
        conn.send(("error", type(err).__name__))
    finally:
        conn.close()


def run_with_time_limit(
    target: Callable[..., Any],
    args: tuple[Any, ...],
    seconds: float,
    *,
    progress: Callable[[], Any] | None = None,
    idle_seconds: float = IDLE_LIMIT_SECONDS,
) -> tuple[str, Any]:
    """Run ``target(*args)`` in its own (spawned) process and end it after ``seconds``.

    With ``progress``, end it too once that value has not changed for ``idle_seconds``. Returns ``("ok", value)``,
    ``("error", exception name)``, ``("timeout", None)`` or ``("idle", None)``. ``target`` must be importable at
    module level (spawn pickles it)."""
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_child, args=(child, target, args), daemon=True)
    proc.start()
    child.close()
    try:
        start = moved = time.monotonic()
        last = progress() if progress else None
        while True:
            now = time.monotonic()
            if progress and (current := progress()) != last:
                last, moved = current, now
            left = seconds - (now - start)
            if progress:
                left = min(left, idle_seconds - (now - moved))
            if left <= 0:
                result = ("timeout" if now - start >= seconds else "idle", None)
                break
            if parent.poll(min(left, 15) if progress else left):
                try:
                    result = parent.recv()
                except EOFError:
                    result = ("error", "EOFError")
                break
    finally:
        if proc.is_alive():
            proc.terminate()
            proc.join(10)
            if proc.is_alive():
                proc.kill()
        proc.join(10)
        parent.close()
    return result


def last_saved(folder: Path) -> tuple[int, int]:
    """How many files a meeting's folder holds and when the newest was written: it changes while a read is alive."""
    try:
        times = [p.stat().st_mtime_ns for p in folder.iterdir()]
    except OSError:
        return (0, 0)
    return (len(times), max(times, default=0))


def _connect_to_gemini() -> bool:
    import socket

    with socket.create_connection((GEMINI_HOST, 443), timeout=10):
        return True


def is_online() -> bool:
    """Whether Gemini's host answers. In its own process, because a frozen name lookup can't be given a time limit."""
    return run_with_time_limit(_connect_to_gemini, (), 30) == ("ok", True)


def wait_online(
    online: Callable[[], bool] = is_online,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Return once Gemini's host answers, looking again every :data:`OFFLINE_WAIT_SECONDS`."""
    waits = 0
    while not online():
        if not waits:
            logger.warning("No connection to Gemini; waiting for it to come back")
        waits += 1
        sleep(OFFLINE_WAIT_SECONDS)
    if waits:
        logger.info("Connected to Gemini again after {} wait(s)", waits)


def transcribe_one(ref: key_state.KeyRef, m: dict[str, Any]) -> str:
    """Pass 1 for one meeting on one free key, in its own process under :func:`time_limit_seconds`.

    A time-out or a crash counts as ``unavailable``: the meeting is tried again later in the run."""
    from llm.gemini import audio_extract as ae

    folder = ae._audio_root() / str(m.get("video_id"))
    kind, value = run_with_time_limit(
        _transcribe_in_process,
        (ref.name, ref.tier, m),
        time_limit_seconds(m),
        progress=lambda: last_saved(folder),
    )
    if kind == "ok" and value in (OK, QUOTA, CREDIT, FAILED, UNAVAILABLE, BLOCKED):
        return value
    if kind == "idle":
        logger.warning(
            "{} saved nothing on {} for {:.0f} min: ended",
            ref.name,
            m.get("video_id"),
            IDLE_LIMIT_SECONDS / 60,
        )
        return UNAVAILABLE
    if kind == "timeout":
        logger.warning(
            "{} hit the time limit on {} ({:.0f} min): ended",
            ref.name,
            m.get("video_id"),
            time_limit_seconds(m) / 60,
        )
    else:
        logger.warning("{} on {}: {} {}", ref.name, m.get("video_id"), kind, value)
    return UNAVAILABLE


def _transcribe_in_process(key_name: str, tier: str, m: dict[str, Any]) -> str:
    """The child process: Pass 1 through the existing ``run_transcribe`` (a free key only)."""
    if tier != "free":
        raise ValueError("free_daily refuses a key that is not free")
    from llm.gemini import audio_extract as ae
    from llm.gemini import failures as fail

    fail.load_env()
    ref = key_state.KeyRef(key_name, tier)

    ns = argparse.Namespace(
        video_id=m["video_id"],
        minutes=float(m["minutes"]),
        slice_minutes=30,
        place=m.get("place") or "",
        state=m.get("state") or "",
        date=m.get("date") or "",
        roster=None,
        key=ref.name,
        cap_usd=1.0,  # billed dollars; a free key bills 0
        allow_paid_keys=False,
        media_url=m.get("media_url"),
        fallback_url=None,
        no_dropout_check=False,
    )
    try:
        code = ae.run_transcribe(ns)
    except ae.InteractionEnded as err:
        # A quota or server ending keeps its own meaning; only a refusal of the video itself is BLOCKED.
        return BLOCKED if err.failure_class == fail.REFUSED else UNAVAILABLE
    outcome = outcome_of(
        code,
        key_state.set_aside().get(ref.name, {}).get("reason"),
        getattr(ns, "failure_class", None),
    )
    if outcome == OK:
        load_now(m["video_id"], ae._audio_root() / m["video_id"])
    return outcome


def outcome_of(code: int, reason: str | None, failure_class: str | None) -> str:
    """Map ``run_transcribe``'s exit code, the key's set-aside reason and ``ns.failure_class`` to an outcome."""
    from llm.gemini import failures as fail

    if (
        code == 0
    ):  # the whole meeting, even if the key ran out partway and the next one finished it
        return OK
    if reason == key_state.REASON_CREDIT:
        return CREDIT
    if code == 5 or reason == key_state.REASON_DAILY:
        return QUOTA
    if failure_class == fail.UNAVAILABLE:
        return UNAVAILABLE
    return FAILED


def load_now(video_id: str, video_dir: Path) -> None:
    """Put a finished meeting in the database at once, so the batch page counts it while the run goes on. A failure is
    logged and left for the load at the end of the run."""
    from llm.claude.load_pass2 import load_meeting

    try:
        logger.info("{}: {:,} turns loaded", video_id, load_meeting(video_dir))
    except Exception as exc:
        logger.warning("{}: not loaded yet: {}", video_id, type(exc).__name__)


def take_run_lock(path: Path) -> IO[str] | None:
    """The open lock file, or ``None`` while another run holds it. The lock ends with the process, however it ends.

    The keys are used one at a time (owner, 2026-12-16), so a hand-started run and the timers' must not overlap."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    return handle


def load_meetings(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError("--meetings must hold a JSON list")
    return data


def main(
    argv: list[str] | None = None,
    *,
    meeting_source: Callable[[], list[dict[str, Any]]] | None = None,
    run_one: RunOne | None = None,
) -> int:
    p = argparse.ArgumentParser(
        description="Daily Gemini Pass 1 on the free keys (#3973)"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="list the keys and meetings; call nothing",
    )
    p.add_argument(
        "--meetings",
        type=Path,
        help="JSON list of unread meetings (video_id, minutes, place, state, date, ...)",
    )
    p.add_argument(
        "--limit", type=int, default=None, help="plan at most this many meetings"
    )
    args = p.parse_args(argv)

    from llm.gemini import failures as fail

    fail.load_env()
    keys = select_free_keys()
    if meeting_source is not None:
        rows = meeting_source()
    elif args.meetings:
        rows = load_meetings(args.meetings)
    else:
        logger.error("Give --meetings (a JSON list of unread 2026 meetings)")
        return 2
    unread = drop_transcribed(rows)
    if len(unread) < len(rows):
        logger.info(
            "{:,} of {:,} meetings already have a transcript; left out",
            len(rows) - len(unread),
            len(rows),
        )
    readable = drop_refused(unread)
    if len(readable) < len(unread):
        logger.info(
            "{:,} meetings left out: Google refused the same part {} times",
            len(unread) - len(readable),
            MAX_REFUSALS,
        )
    plan = order_meetings(readable)[: args.limit]

    print(
        f"Free keys ({len(keys)}): "
        + (", ".join(f"{k.name} [{k.tier}]" for k in keys) or "none")
    )
    print(f"Meetings planned: {len(plan)}")
    for i, m in enumerate(plan, 1):
        flags = ("data-center " if is_data_center(m) else "") + (
            "public-comment" if has_public_comment(m) else ""
        )
        print(
            f"{i:>4}. {m.get('video_id')} {m.get('state')} {m.get('place')} {m.get('date')} {flags}".rstrip()
        )
    if args.dry_run:
        return 0
    if not keys:
        logger.error("No working free key: {}", key_state.all_set_aside_message())
        return 3
    from llm.gemini import audio_extract as ae

    lock = take_run_lock(ae._audio_root().parent / "gemini_free_daily" / "run.lock")
    if lock is None:
        logger.warning("Another free run is using the keys; nothing to do")
        return 0
    with lock:
        report = run_keys(
            keys,
            plan,
            run_one or transcribe_one,
            aside_reason=lambda name: key_state.set_aside().get(name, {}).get("reason"),
            before_each=wait_online if run_one is None else lambda: None,
        )
    logger.success(
        "Free daily run: {} read, {} left", len(report["done"]), report["left"]
    )
    for name, why in report["stopped"].items():
        logger.info("{} stopped: {}", name, why)
    for name, n in report["pauses"].items():
        logger.info("{} paused {} time(s) after failures in a row", name, n)
    if report["gave_up"]:
        logger.warning(
            "Unavailable or refused after {} tries: {}",
            MAX_TRIES,
            ", ".join(map(str, report["gave_up"])),
        )
    if report["failed"]:
        logger.warning(
            "Refused (not tried again): {}", ", ".join(map(str, report["failed"]))
        )
    if report["set_aside"]:
        logger.warning("Keys set aside (402): {}", ", ".join(report["set_aside"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
