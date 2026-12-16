"""Pass 1 (the Gemini transcript) through the Gemini Batch API: ``submit`` and ``collect`` (#3098, plan #3040 4c).

``python -m llm.gemini.audio_extract submit --meetings <file> --cap-usd <x>`` sends the same slices and prompt as
``transcribe`` (:func:`llm.gemini.audio_extract.transcribe_prompt`, the 30-minute YouTube slices at fps 0.05) as one
batch job at the batch rate in ``prices.yaml``. ``collect --job <id>`` saves each slice's reply under the names
``transcribe`` uses (``transcribe-<stamp>-<start>-raw.json``), so ``saved_slice`` reuse, ``spent_on_disk`` and
``restitch`` work on them unchanged, and writes the stitched ``transcribe-<stamp>.txt`` for every meeting whose slices
are all saved.

Cost cap, same rules as ``transcribe``: before the job is created every slice's worst case (``slice_worst_usd`` at the
batch rate) is written to a ``*-batch-pending.json`` file, and a meeting is sent only if what is already spent or
reserved on disk (``spent_on_disk``) plus its slices' worst cases stays under ``--cap-usd``. A reply is saved before its
reservation is settled, so a crash counts it twice at worst, never not at all. A saved batch reply is priced at the
batch rate by ``spent_on_disk`` (it carries ``"api_mode": "batch"``). A job that ends without results keeps its
reservations: a cancelled or expired job may have billed finished requests that we cannot see, and a cap never guesses
low. Submit refuses to run without a sourced batch price for the model in ``prices.yaml``.

UNVERIFIED (#3098): whether the Batch API accepts a YouTube URL as ``file_data`` with ``video_metadata`` (fps and
offsets). Until the owner approves the 2-meeting verification run, nothing here has met the real API, and ``batch``
(``run_batch``) stays interactive. The request lines are in the ``generateContent`` shape, as ``batch_backlog`` uses.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.gemini import audio_extract as ae
from llm.gemini import batch_backlog as bb

#: The saved reply's ``api_mode``; :func:`llm.gemini.audio_extract.spent_on_disk` prices it at the batch rate.
API_MODE = "batch"
#: Separates the video id from the slice start in a request's ``key`` (a YouTube id never holds it).
KEY_SEP = ":"


def jobs_dir() -> Path:
    root = Path(os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5]))
    d = root / "data" / "cache" / "gemini_audio_batches"
    d.mkdir(parents=True, exist_ok=True)
    return d


def request_key(video_id: str, start: int) -> str:
    return f"{video_id}{KEY_SEP}{start}"


def split_key(key: str) -> tuple[str, int]:
    video_id, _, start = key.rpartition(KEY_SEP)
    return video_id, int(start)


def build_request(
    meeting: dict[str, Any], start: int, end: int, max_out: int
) -> dict[str, Any]:
    """One line of the batch input file: the interactive slice request in the ``generateContent`` shape."""
    prompt = ae.transcribe_prompt(
        meeting["place"], meeting["state"], meeting["date"], meeting.get("roster"), end - start
    )
    return {
        "key": request_key(meeting["video_id"], start),
        "request": {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "file_data": {"file_uri": ae.youtube_url(meeting["video_id"])},
                            "video_metadata": {
                                "fps": ae.FPS,
                                "start_offset": f"{start}s",
                                "end_offset": f"{end}s",
                            },
                        },
                        {"text": prompt},
                    ],
                }
            ],
            "generation_config": {"max_output_tokens": max_out},
        },
    }


def normalize_usage(response: dict[str, Any] | None) -> dict[str, Any]:
    """A batch response's ``usageMetadata`` as the interaction-shaped ``usage`` block ``gemini_usage_cost`` prices."""
    meta = (response or {}).get("usageMetadata") or (response or {}).get("usage_metadata") or {}

    def pick(*names: str) -> int:
        for n in names:
            if meta.get(n) is not None:
                return int(meta[n])
        return 0

    rows = []
    for d in meta.get("promptTokensDetails") or meta.get("prompt_tokens_details") or []:
        n = d.get("tokenCount", d.get("token_count"))
        if n:
            rows.append({"modality": str(d.get("modality") or "").lower(), "tokens": int(n)})
    return {
        "total_input_tokens": pick("promptTokenCount", "prompt_token_count"),
        "total_output_tokens": pick("candidatesTokenCount", "candidates_token_count"),
        "total_thought_tokens": pick("thoughtsTokenCount", "thoughts_token_count"),
        "input_tokens_by_modality": rows,
    }


def saved_reply(job_id: str, key: str, text: str, response: dict[str, Any]) -> dict[str, Any]:
    """A collected slice in the shape of a completed interaction, so every reader of ``*-raw.json`` takes it."""
    return {
        "id": f"batch:{job_id}:{key}",
        "status": "completed",
        "api_mode": API_MODE,
        "usage": normalize_usage(response),
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
    }


def _slice_starts(minutes: float, slice_len: int) -> list[int]:
    return list(range(0, int(minutes * 60), slice_len))


def _client(key_name: str) -> Any:
    from llm.gemini.genai_text_client import _client_for

    value = dict(ae._api_keys()).get(key_name)
    if not value:
        raise RuntimeError(f"{key_name} is not set")
    return _client_for(value)


def _pending_path(video_id: str, job_stamp: str, start: int) -> Path:
    return ae._cache_dir(video_id) / f"transcribe-{job_stamp}-{start:05d}-batch-pending.json"


def dedupe_meetings(meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the first entry of each ``video_id``. Two entries would send the same slice twice under one request key and
    one pending file, so two slices would be billed and only one counted."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for m in meetings:
        if m["video_id"] in seen:
            logger.warning("{}: listed more than once; sending it once", m["video_id"])
            continue
        seen.add(m["video_id"])
        out.append(m)
    return out


def _is_over(outcome: str) -> bool:
    return outcome == "saved_over_worst_case" or outcome.startswith("failed_over_worst_case")


#: A slice billed for more output plus thinking tokens than its ``max_output_tokens`` (#3146). No token-rate raise fixes
#: that, so it blocks submit until ``release`` clears it on purpose.
OUTPUT_OVERRUN = "blocked_output_overrun"


RELEASED_OVERRUN = "released_output_overrun"


def _is_overrun(outcome: str) -> bool:
    return outcome.startswith(OUTPUT_OVERRUN)


def _was_overrun(outcome: str) -> bool:
    """An overrun, held or released: either way its observed input rate still counts for the rate block."""
    return _is_overrun(outcome) or outcome == RELEASED_OVERRUN


def _is_no_usage(outcome: str) -> bool:
    return outcome == "saved_no_usage" or outcome.startswith("failed_no_usage")


def over_worst_case_requirements() -> dict[str, float]:
    """``{job id: token rate needed}`` for jobs with a collected slice over its worst case, while the code's
    ``VIDEO_TOKENS_PER_SECOND`` is still below that need.

    The reservation rate was too low for those jobs, and a new submit would reserve at the same too-low rate, so the cap
    could be passed. A job clears only when the constant reaches the highest rate the job observed (``observed_rate``,
    stored at collect). A job flagged on cost alone (its observed rate under the rate it was sent at) clears once the
    constant is raised above the rate it was sent at."""
    bad: dict[str, float] = {}
    for f in sorted(jobs_dir().glob("*.json")):
        try:
            m = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(m, dict) or "slices" not in m:
            continue
        outcomes = list((m.get("results") or {}).values())
        sent_at = float(m.get("video_tokens_per_second", 0))
        observed = float(m.get("observed_rate") or 0)
        # an output overrun also read more input than reserved when the observed rate passed the one it was sent at
        # (release clears only the overrun, never that rate requirement)
        over = any(_is_over(v) for v in outcomes) or (any(_was_overrun(v) for v in outcomes) and observed > sent_at)
        if not over:
            continue
        if observed > sent_at:
            if ae.VIDEO_TOKENS_PER_SECOND < observed:
                bad[f.stem] = observed
        elif ae.VIDEO_TOKENS_PER_SECOND <= sent_at:
            bad[f.stem] = sent_at + 1
    return bad


def output_overrun_jobs() -> dict[str, list[str]]:
    """``{job id: [slice keys]}`` with an output overrun not yet cleared by ``release`` (#3146).

    The API billed a slice for more output plus thinking than the ``max_output_tokens`` it was sent with, so the worst
    case behind ``--cap-usd`` was wrong for reasons ``VIDEO_TOKENS_PER_SECOND`` can't fix: submit stays refused until an
    operator checks the slice and runs ``release`` for it."""
    held: dict[str, list[str]] = {}
    for f in sorted(jobs_dir().glob("*.json")):
        try:
            m = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(m, dict) or "slices" not in m:
            continue
        keys = [k for k, v in (m.get("results") or {}).items() if _is_overrun(v)]
        if keys:
            held[f.stem] = keys
    return held


def over_worst_case_jobs() -> list[str]:
    """Ids of the jobs :func:`over_worst_case_requirements` names."""
    return list(over_worst_case_requirements())


def observed_rate(usage: dict[str, Any], seconds: int) -> float:
    """Input tokens a second of video a reply was billed for, after the prompt allowance (the reservation's formula)."""
    if seconds <= 0:
        return 0.0
    return max(0.0, (usage["total_input_tokens"] - ae.SLICE_PROMPT_TOKENS_MAX) / seconds)


def outstanding_slice(video_id: str, start: int) -> Path | None:
    """The still-reserved ``*-batch-pending.json`` of a slice an earlier job holds (``requests > 0``), if any."""
    for f in sorted(ae._cache_dir(video_id).glob(f"transcribe-*-{start:05d}-batch-pending.json")):
        try:
            if int(json.loads(f.read_text()).get("requests") or 0) > 0:
                return f
        except (OSError, ValueError, AttributeError):
            return f  # unreadable: cannot prove it is settled, so treat it as outstanding
    return None


def plan_requests(
    meetings: list[dict[str, Any]], cap_usd: float, slice_len: int, rates_mode: str = "batch"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, float]]:
    """Choose the slices to send. Returns ``(slices, left_out, spent)``.

    A slice already saved for its video is reused (not sent). A meeting is sent whole or not at all: its unsaved slices'
    worst cases, added to everything spent or reserved on disk for the list and for the meetings chosen before it, must
    stay under ``cap_usd``. ``slices`` are ``{"video_id", "start", "end", "worst", "meeting"}``; ``left_out`` are
    ``{"video_id", "reason"}``."""
    meetings = dedupe_meetings(meetings)
    ids = [m["video_id"] for m in meetings]
    spent = ae.spent_on_disk(ids)
    committed = spent
    max_out = ae.slice_max_output_tokens(slice_len)
    slices: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    for m in meetings:
        seconds = int(m["minutes"] * 60)
        out_dir = ae._cache_dir(m["video_id"])
        mine: list[dict[str, Any]] = []
        for start in range(0, seconds, slice_len):
            end = min(start + slice_len, seconds)
            if ae.saved_slice(out_dir, start) is not None:
                continue
            held = outstanding_slice(m["video_id"], start)
            if held is not None:
                logger.warning("{} slice {}s is already in a batch job ({}); not sent again", m["video_id"], start, held.name)
                continue
            req = build_request(m, start, end, max_out)
            prompt = req["request"]["contents"][0]["parts"][1]["text"]
            worst = ae.slice_worst_usd(
                end - start,
                max_out,
                rates_mode,
                prompt_tokens=max(ae.SLICE_PROMPT_TOKENS_MAX, len(prompt.encode("utf-8"))),
            )
            reserved_in = (end - start) * ae.VIDEO_TOKENS_PER_SECOND + max(
                ae.SLICE_PROMPT_TOKENS_MAX, len(prompt.encode("utf-8"))
            )
            mine.append(
                {"video_id": m["video_id"], "start": start, "end": end, "worst": worst, "line": req,
                 "reserved_input_tokens": reserved_in}
            )
        need = sum(s["worst"] for s in mine)
        if committed + need > cap_usd:
            left.append(
                {
                    "video_id": m["video_id"],
                    "reason": f"worst case ${need:.4f} would pass the ${cap_usd:.2f} cap (${committed:.4f} spent or reserved)",
                }
            )
            continue
        committed += need
        slices.extend(mine)
    return slices, left, {"spent": spent, "committed": committed}


def run_submit(ns: argparse.Namespace) -> int:
    """Create one batch job for the Pass 1 slices of a meeting list. Exit codes: 0 job created (or dry run); 2 nothing to send."""
    ae.gemini_rates(API_MODE)  # raises when prices.yaml has no sourced batch rate: never guess a price
    bad = over_worst_case_requirements()
    if bad:
        logger.error(
            "Refusing to submit: job(s) {} had a slice cost over its worst case, so reservations at "
            "VIDEO_TOKENS_PER_SECOND={} are too low. Raise it in audio_extract to at least {:.1f} first",
            ", ".join(bad), ae.VIDEO_TOKENS_PER_SECOND, max(bad.values()),
        )
        return 5
    overrun = output_overrun_jobs()
    if overrun:
        logger.error(
            "Refusing to submit: slice(s) {} were billed for more output plus thinking tokens than their "
            "max_output_tokens, so the worst case behind --cap-usd does not hold. A token-rate raise does not fix this: "
            "check the slices, then clear each with `release --job <id> --key <slice>`",
            ", ".join(f"{j} {k}" for j, ks in overrun.items() for k in ks),
        )
        return 5
    meetings = dedupe_meetings(json.loads(Path(ns.meetings).read_text()))
    slice_len = int(ns.slice_minutes * 60)
    slices, left, totals = plan_requests(meetings, ns.cap_usd, slice_len)
    for row in left:
        logger.warning("{}: left out: {}", row["video_id"], row["reason"])
    if not slices:
        logger.error("Nothing to send")
        print(json.dumps({"sent": 0, "left_out": left}, indent=1))
        return 2
    job_stamp = ae._run_stamp()
    worst_total = sum(s["worst"] for s in slices)
    summary = {
        "slices": len(slices),
        "meetings": len({s["video_id"] for s in slices}),
        "worst_case_usd": round(worst_total, 4),
        "spent_or_reserved_before_usd": round(totals["spent"], 4),
        "cap_usd": ns.cap_usd,
        "left_out": left,
    }
    requests_file = jobs_dir() / f"{job_stamp}-requests.jsonl"
    requests_file.write_text("\n".join(json.dumps(s["line"]) for s in slices) + "\n", encoding="utf-8")
    if ns.dry_run:
        print(json.dumps({**summary, "dry_run": True, "requests_file": str(requests_file)}, indent=1))
        return 0
    client = _client(ns.key)
    # reserved on disk before the job exists, so a crash can't lose a request that may be billed
    reserved: list[ae.PendingRequests] = []
    for s in slices:
        pending = ae.PendingRequests(_pending_path(s["video_id"], job_stamp, s["start"]), s["worst"])
        pending.sent()
        s["pending_file"] = str(pending.path)
        reserved.append(pending)
    manifest_path = jobs_dir() / f"{job_stamp}.json"
    manifest = {
        "job_id": job_stamp,
        "job_name": None,
        "provisional": True,
        "model": ae.MODEL,
        "api_mode": API_MODE,
        "key": ns.key,
        "cap_usd": ns.cap_usd,
        "slice_len": slice_len,
        "video_tokens_per_second": ae.VIDEO_TOKENS_PER_SECOND,
        "prompt_version": ae.PROMPT_VERSION,
        "requests_file": str(requests_file),
        "meetings": {m["video_id"]: m for m in meetings},
        "slices": {
            request_key(s["video_id"], s["start"]): {
                "video_id": s["video_id"],
                "start": s["start"],
                "end": s["end"],
                "worst_usd": s["worst"],
                "reserved_input_tokens": s["reserved_input_tokens"],
                "pending_file": s["pending_file"],
            }
            for s in slices
        },
        "left_out": left,
    }
    # written with the reservations and no job name before the job exists (#3146): a crash between create_job and the
    # write below leaves a manifest that names every reservation, so an operator can find the job in the Google
    # console and settle it with ``release``
    manifest_path.write_text(json.dumps(manifest, indent=1))

    def release() -> None:
        for p in reserved:
            p.settled()

    try:
        job = bb.create_job(client, requests_file, model=ae.MODEL, display_name=f"audio-pass1-{job_stamp}")
    except Exception as err:
        # A 4xx refusal queued nothing and bills nothing. Anything else (a dropped connection) may have created the
        # job, so the reservations and the provisional manifest stay on disk.
        code = getattr(err, "code", None)
        if isinstance(code, int) and 400 <= code < 500:
            release()
            manifest_path.unlink(missing_ok=True)
        raise
    manifest["job_name"] = job.name
    manifest.pop("provisional")
    manifest_path.write_text(json.dumps(manifest, indent=1))
    logger.success("Batch job {} created: {} slices, worst case ${:.4f}", job.name, len(slices), worst_total)
    print(json.dumps({**summary, "job": job_stamp, "job_name": job.name}, indent=1))
    return 0


def _settle(pending_file: str | None) -> None:
    if pending_file and Path(pending_file).is_file():
        ae.PendingRequests.load(Path(pending_file)).settled()


def stitch_meeting(
    video_id: str, meeting: dict[str, Any], slice_len: int, stamp: str
) -> dict[str, Any] | None:
    """Write ``transcribe-<stamp>.txt`` once every slice of the meeting has a saved reply, as ``run_transcribe`` does.

    A missing last slice counts as past the video's end when speech already ran to within ``END_MARGIN_S`` of it (the
    length is estimated, so the last slice can start beyond the video). Returns the result row, or ``None`` when a slice
    is still missing."""
    out_dir = ae._cache_dir(video_id)
    seconds = int(meeting["minutes"] * 60)
    lines: list[str] = []
    for start in range(0, seconds, slice_len):
        end = min(start + slice_len, seconds)
        raw = ae.saved_slice(out_dir, start)
        if raw is None:
            if ae.video_ended_before(start, end, seconds, lines):
                break
            return None
        lines.extend(
            ae.absolute_lines(ae._find_text(raw), start, slice_no=start // slice_len + 1, slice_len=slice_len)
        )
    path = out_dir / f"transcribe-{stamp}.txt"
    path.write_text("\n".join(lines))
    result = {"video_id": video_id, "turns": len(lines), "complete": True, "file": str(path), "api_mode": API_MODE}
    (out_dir / f"transcribe-{stamp}.json").write_text(json.dumps(result, indent=1))
    return result


def _explicit_error(line: str) -> bool:
    """Whether a result line is a request-level ``error`` row (nothing was generated), not just a missing response."""
    try:
        row = json.loads(line)
    except ValueError:
        return False
    return isinstance(row, dict) and bool(row.get("error"))


def _has_usage(usage: dict[str, Any]) -> bool:
    return bool(usage["total_input_tokens"])


def collect_lines(manifest: dict[str, Any], lines: list[str], stamp: str) -> dict[str, str]:
    """Save every result line of an ended job. Returns ``{slice key: outcome}``; idempotent (a key with an outcome in
    the manifest is skipped, and a rerun's reply has the same id so ``spent_on_disk`` counts it once).

    A reservation is released only when what the slice cost is on disk (a saved reply with usage, or an ended state
    with usage) or the request itself errored (an ``error`` row: nothing was generated). Anything else that may have
    been billed keeps its reservation: a reply with no usage block (``saved_no_usage``), an empty response with no
    usage (``failed_no_usage``), a result line with neither response nor error. A key that comes back twice has its
    later lines' usage saved under their own ids, so a second billed reply is counted, never dropped.
    Also stores ``manifest["observed_rate"]``, the highest input tokens a second of video any reply was billed for."""
    results: dict[str, str] = dict(manifest.get("results") or {})
    max_out = ae.slice_max_output_tokens(int(manifest["slice_len"]))
    seen_now: dict[str, int] = {}
    rate = float(manifest.get("observed_rate") or 0)
    for line in lines:
        parsed = bb.parse_result_line(line)
        if parsed is None:
            continue
        key, text, response, error = parsed
        info = manifest["slices"].get(key)
        if info is None:
            logger.warning("Result line for unknown key {!r} ignored", key)
            continue
        seen_now[key] = seen_now.get(key, 0) + 1
        out_dir = ae._cache_dir(info["video_id"])
        start = info["start"]
        usage = normalize_usage(response)
        if key in results or seen_now[key] > 1:
            # a repeat: its usage may be billed too, so save it under its own id; never settle or overwrite anything
            if response and _has_usage(usage):
                n = seen_now[key]
                extra = {"id": f"batch:{manifest['job_id']}:{key}:repeat{n}", "status": "incomplete", "api_mode": API_MODE, "usage": usage}
                (out_dir / f"transcribe-{stamp}-{start:05d}-repeat{n}-ended.json").write_text(json.dumps(extra, indent=1))
            logger.error("{} slice {}s: result line repeated; its usage is counted but nothing else changes", info["video_id"], start)
            continue
        seconds = info["end"] - start
        cost = ae.gemini_usage_cost(usage, API_MODE) if response else 0.0
        reserved_in = info.get("reserved_input_tokens")
        if reserved_in is None:  # a manifest from before the input check: rebuild it from the rate it was sent at
            reserved_in = seconds * float(manifest.get("video_tokens_per_second") or ae.VIDEO_TOKENS_PER_SECOND) + ae.SLICE_PROMPT_TOKENS_MAX
        if _has_usage(usage):
            rate = max(rate, observed_rate(usage, seconds))
        over = _has_usage(usage) and (usage["total_input_tokens"] > reserved_in or cost > info["worst_usd"])
        billed_out = usage["total_output_tokens"] + usage["total_thought_tokens"]
        overrun = bool(response) and billed_out > max_out
        if overrun:
            logger.error(
                "{} slice {}s was billed for {} output plus thinking tokens, past its max_output_tokens {}: "
                "submit is refused until `release --job {} --key {}` clears it",
                info["video_id"], start, billed_out, max_out, manifest["job_id"], key,
            )
        if over:
            logger.error(
                "{} slice {}s read {} input tokens (reserved {}) and cost ${:.4f} (worst case ${:.4f}): "
                "check VIDEO_TOKENS_PER_SECOND",
                info["video_id"], start, usage["total_input_tokens"], int(reserved_in), cost, info["worst_usd"],
            )
        if text is not None:
            raw = saved_reply(manifest["job_id"], key, text, response or {})
            # saved before the reservation is settled: a crash between the two counts it twice, never not at all
            (out_dir / f"transcribe-{stamp}-{start:05d}-raw.json").write_text(json.dumps(raw, indent=1))
            raw_usage = (response or {}).get("usageMetadata") or (response or {}).get("usage_metadata") or {}
            no_output_count = (
                raw_usage.get("candidatesTokenCount") is None and raw_usage.get("candidates_token_count") is None
            )
            if not _has_usage(usage) or no_output_count:
                # the cost is unknown or under-priced (no input count, or text with no output count): keep the reservation.
                # An input count over the reserved one still flags the job, so submit stays blocked at a too-low rate.
                results[key] = "saved_over_worst_case" if over else "saved_no_usage"
                logger.error(
                    "{} slice {}s: reply has incomplete usageMetadata; its worst case ${:.4f} stays counted",
                    info["video_id"], start, info["worst_usd"],
                )
            else:
                _settle(info.get("pending_file"))
                results[key] = OUTPUT_OVERRUN if overrun else "saved_over_worst_case" if over else "saved"
            if usage["total_output_tokens"] + usage["total_thought_tokens"] >= max_out:
                logger.warning("{} slice {}s wrote the output cap: its transcript may be cut short", info["video_id"], start)
        else:
            if response is not None and _has_usage(usage):
                # answered but empty (a safety stop, the output cap with no text): billed, so keep what it cost
                ended = {"id": f"batch:{manifest['job_id']}:{key}", "status": "incomplete", "api_mode": API_MODE, "usage": usage}
                (out_dir / f"transcribe-{stamp}-{start:05d}-ended.json").write_text(json.dumps(ended, indent=1))
                _settle(info.get("pending_file"))
                if overrun:
                    results[key] = f"{OUTPUT_OVERRUN}: {error}"
                else:
                    results[key] = f"failed_over_worst_case: {error}" if over else f"failed: {error}"
            elif _explicit_error(line):
                _settle(info.get("pending_file"))  # an errored request generated nothing and is not billed
                results[key] = f"failed: {error}"
            else:
                # a response (or a bare line) with no usage: it may have been generated and billed, so the worst case stays
                results[key] = f"failed_no_usage: {error}"
                logger.error(
                    "{} slice {}s: {} with no usage; its worst case ${:.4f} stays counted",
                    info["video_id"], start, error, info["worst_usd"],
                )
            logger.error("{} slice {}s: {}", info["video_id"], start, error)
        try:
            from llm.usage.calls import LLMCallUsage, record_llm_call

            record_llm_call(
                provider="gemini", model=manifest["model"],
                usage=LLMCallUsage(
                    input_token_count=usage["total_input_tokens"],
                    output_token_count=usage["total_output_tokens"],
                    thinking_token_count=usage["total_thought_tokens"],
                ),
                is_ok=text is not None, error_type=None if text is not None else "BatchRequestFailed",
                api_mode=API_MODE, stage="audio_transcribe", video_id=info["video_id"],
            )
        except Exception as err:  # noqa: BLE001 - usage logging must never lose a paid reply
            logger.warning("Usage row not written: {}", err)
    for key in manifest["slices"]:
        results.setdefault(key, "pending")
    manifest["observed_rate"] = round(rate, 3)
    return results


def run_collect(ns: argparse.Namespace) -> int:
    """Collect an ended job. Exit codes: 0 collected; 2 no such job; 3 ended without results (reservations kept);
    4 not ended yet; 5 collected, but a slice cost over its worst case or read more input tokens than reserved (later submits are
    refused); 6 collected, but a reply had no usage (its worst case stays counted)."""
    path = jobs_dir() / f"{ns.job}.json"
    if not path.is_file():
        logger.error("No manifest for job {}", ns.job)
        return 2
    manifest = json.loads(path.read_text())
    if manifest.get("collected"):
        logger.warning("Job {} was already collected", ns.job)
        return 0
    if not manifest.get("job_name"):
        logger.error(
            "Job {} has no job name: submit stopped between creating the job and saving its name. Its reservations "
            "stay counted. Find the job (display name audio-pass1-{}) in the Google console, then settle it with "
            "`release --job {}`",
            ns.job, ns.job, ns.job,
        )
        return 3
    client = _client(manifest["key"])
    job = client.batches.get(name=manifest["job_name"])
    state = bb._state_name(job)
    manifest["state"] = state
    if state in bb.ENDED_WITHOUT_RESULTS:
        path.write_text(json.dumps(manifest, indent=1))
        logger.error(
            "{} ended as {}: no results. Its reservations stay counted (finished requests of a cancelled or expired job "
            "may have been billed); check the usage in the Google console before clearing them",
            manifest["job_name"], state,
        )
        return 3
    if state not in bb.ENDED_WITH_RESULTS:
        logger.warning("{} is {}; collect it again later", manifest["job_name"], state)
        return 4
    result_file = getattr(getattr(job, "dest", None), "file_name", None)
    if not result_file:
        logger.error("{} ended but names no result file", manifest["job_name"])
        return 3
    data = client.files.download(file=result_file)
    stamp = ae._run_stamp()
    (jobs_dir() / f"{ns.job}-results.jsonl").write_bytes(data)
    manifest["results"] = collect_lines(manifest, data.decode("utf-8").splitlines(), stamp)
    stitched: dict[str, Any] = {}
    for vid, meeting in manifest["meetings"].items():
        row = stitch_meeting(vid, meeting, int(manifest["slice_len"]), stamp)
        if row is not None:
            stitched[vid] = row["file"]
    manifest["stitched"] = stitched
    manifest["collected"] = True
    path.write_text(json.dumps(manifest, indent=1))
    spent = ae.spent_on_disk(list(manifest["meetings"]))
    saved = sum(1 for v in manifest["results"].values() if v.startswith("saved"))
    logger.success("Job {}: {} of {} slices saved, {} meetings stitched", ns.job, saved, len(manifest["slices"]), len(stitched))
    print(json.dumps({"job": ns.job, "slices_saved": saved, "slices": len(manifest["slices"]),
                      "stitched": stitched, "spent_on_disk_usd": spent}, indent=1))
    if any(_is_overrun(v) for v in manifest["results"].values()):
        logger.error("Job {}: a slice was billed past its max_output_tokens; submit is refused until `release` clears it", ns.job)
        return 5
    if any(_is_over(v) for v in manifest["results"].values()):
        logger.error("Job {}: a slice cost over its worst case; submit is refused until the token rate is raised", ns.job)
        return 5
    if any(_is_no_usage(v) for v in manifest["results"].values()):
        logger.error("Job {}: a reply came back with no usage; its worst case stays counted, check the Google console", ns.job)
        return 6
    return 0


def _releasable(manifest: dict[str, Any], key: str) -> tuple[bool, bool]:
    """``(reservation kept, output overrun held)`` for one slice of a job."""
    info = manifest["slices"][key]
    kept = False
    pending_file = info.get("pending_file")
    if pending_file and Path(pending_file).is_file():
        try:
            kept = int(json.loads(Path(pending_file).read_text()).get("requests") or 0) > 0
        except (OSError, ValueError, AttributeError):
            kept = True  # unreadable: still counted by spent_on_disk, so it can be released
    return kept, _is_overrun(str((manifest.get("results") or {}).get(key, "")))


def run_release(ns: argparse.Namespace) -> int:
    """Settle what a job still holds, after the operator has checked the Google console (#3146).

    Lists every slice of the job (or the one ``--key``) that keeps a reservation (``failed_no_usage``,
    ``saved_no_usage``, a slice missing from a partial result file, a job that ended without results or lost its name)
    or holds an output overrun, then, unless ``--dry-run``, settles each reservation, clears each overrun and appends
    ``{key, released_at, reason}`` to the manifest's ``release_log``. A job that may still be running is refused: its
    requests can still be billed. Exit codes: 0 released (or listed); 2 no such job or slice; 3 the job may still be
    running, nothing released."""
    path = jobs_dir() / f"{ns.job}.json"
    if not path.is_file():
        logger.error("No manifest for job {}", ns.job)
        return 2
    manifest = json.loads(path.read_text())
    if ns.key and ns.key not in manifest["slices"]:
        logger.error("Job {} has no slice {}", ns.job, ns.key)
        return 2
    ended = manifest.get("collected") or manifest.get("state") in bb.ENDED_WITHOUT_RESULTS
    if manifest.get("job_name") and not ended:
        logger.error(
            "Job {} is not collected and has not ended without results; its requests may still be billed. "
            "Run `collect --job {}` first",
            ns.job, ns.job,
        )
        return 3
    results: dict[str, str] = dict(manifest.get("results") or {})
    rows: list[dict[str, Any]] = []
    for key in [ns.key] if ns.key else list(manifest["slices"]):
        kept, overrun = _releasable(manifest, key)
        if kept or overrun:
            reason = results.get(key) or ("job name lost at submit" if not manifest.get("job_name") else "pending")
            rows.append({"key": key, "reservation_kept": kept, "output_overrun": overrun,
                         "worst_usd": manifest["slices"][key]["worst_usd"], "reason": reason})
    print(json.dumps({"job": ns.job, "dry_run": bool(ns.dry_run), "slices": rows}, indent=1))
    if not rows:
        logger.info("Job {}: nothing to release", ns.job)
        return 0
    if ns.dry_run:
        logger.info("Job {}: {} slice(s) would be released; check the Google console, then run again without --dry-run",
                    ns.job, len(rows))
        return 0
    if not manifest.get("job_name"):
        logger.warning(
            "Job {} has no job name: release only after the Google console shows the job audio-pass1-{} ended "
            "(or was never created)", ns.job, ns.job,
        )
    log: list[dict[str, Any]] = list(manifest.get("release_log") or [])
    now = datetime.now(UTC).isoformat(timespec="seconds")
    for row in rows:
        if row["output_overrun"]:
            results[row["key"]] = RELEASED_OVERRUN
        log.append({"key": row["key"], "released_at": now, "reason": row["reason"]})
    manifest["results"] = results
    manifest["release_log"] = log
    # the log is written before any reservation is settled: a crash in between leaves reservations counted, never lost
    path.write_text(json.dumps(manifest, indent=1))
    for row in rows:
        info = manifest["slices"][row["key"]]
        if row["reservation_kept"]:
            pending = Path(info["pending_file"])
            try:
                ae.PendingRequests.load(pending).settled()
            except (OSError, ValueError, AttributeError):
                pending.unlink(missing_ok=True)
    logger.success("Job {}: released {} slice(s)", ns.job, len(rows))
    return 0
