#!/usr/bin/env python3
"""
Policy analysis via **AI Studio API** + **text transcript** (max free volume).

Pipeline:
1. Load speaker hints from ``_contact_images/contacts.json`` (optional).
2. Fetch YouTube captions (free) via ``youtube_transcript_api``.
3. Optional **diarization post-processing** on local Opus/audio (WhisperX + pyannote).
4. Call ``gemini-2.5-flash-lite`` (or ``GEMINI_FLASH_LITE_MODEL``) with ``policy_analysis_part_1.md``.
5. Optional ``--run-part-2``: same API with ``policy_analysis_part_2.md`` → ``*_report.md``.

This does **not** open gemini.google.com or send video to the browser UI.

Full pipeline (local captions → JSON + Markdown)::

    python -m llm.gemini.meeting_transcript_policy \\
        --from-bronze --jurisdiction-id municipality_0177256 --state AL \\
        --use-local-transcript --run-part-2 --limit 5

Markdown only from existing analysis JSON::

    python -m llm.gemini.meeting_transcript_policy \\
        --part-2-only --jurisdiction-id municipality_0177256 --limit 5

Examples::

    export GEMINI_API_KEY=...   # from https://aistudio.google.com/apikey

    # YouTube captions only (no GPU, no HF token)
    python -m llm.gemini.meeting_transcript_policy \\
        --video-id ajsME66iXbY \\
        --jurisdiction-id municipality_0177256 \\
        --state AL

    # Merge WhisperX speaker labels into caption lines, then Flash-Lite
    python -m llm.gemini.meeting_transcript_policy \\
        --video-id ajsME66iXbY \\
        --audio-path data/cache/youtube_audio/al/tuscaloosa/ajsME66iXbY.opus \\
        --diarize

    # Transcript only (no API call)
    python -m llm.gemini.meeting_transcript_policy --video-id ajsME66iXbY --transcript-only

    # Northport: N newest meetings that already have bronze captions → analyze (Part 1 + 2)
    python -m llm.gemini.meeting_transcript_policy \\
        --newest 5 --jurisdiction-id municipality_0155200 --state AL
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from loguru import logger

_REPO_ROOT = Path(__file__).resolve().parents[5]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _db_events_enabled(args: argparse.Namespace) -> bool:
    """Whether to stamp analysis/report outcomes onto bronze_event_youtube."""
    if getattr(args, "no_db_events", False):
        return False
    return os.getenv("POLICY_RECORD_DB_EVENTS", "1").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def _rel_to_repo(path: Path) -> str:
    """Repo-relative path string, falling back to the absolute path."""
    try:
        return str(path.resolve().relative_to(_REPO_ROOT))
    except ValueError:
        return str(path)


def _record_policy_event_safe(
    video_id: str,
    *,
    stage: str,
    ok: bool,
    path: Path | None = None,
    error: str | None = None,
    database_url: str | None = None,
    tier: str = "light",
) -> None:
    """Thin best-effort wrapper around ``record_policy_event`` (never raises)."""
    if not (video_id or "").strip():
        return
    try:
        from llm.gemini.persist_policy_analysis_bronze import record_policy_event

        record_policy_event(
            video_id,
            stage=stage,
            ok=ok,
            path=_rel_to_repo(path) if path is not None else None,
            error=error,
            database_url_override=database_url or _database_url(None),
            tier=tier,
        )
    except Exception as exc:  # noqa: BLE001 - tracking must never break the pipeline
        logger.warning("policy event record skipped for {} ({}): {}", video_id, stage, exc)


def uses_only_deepseek(model: str = "", part_2_model: str = "") -> bool:
    """True when every model this run will call is a ``deepseek-*`` model.

    ``--model`` drives Part 1; Part 2 uses ``--part-2-model`` and falls back to
    ``--model``. An empty ``--model`` means the Gemini default, so it is not DeepSeek.
    """
    part_1 = (model or "").strip()
    part_2 = (part_2_model or "").strip() or part_1
    return part_1.startswith("deepseek") and part_2.startswith("deepseek")


def uses_no_gemini_key(model: str = "", part_2_model: str = "") -> bool:
    """True when no model this run will call is a Gemini model.

    Each of Part 1 and Part 2 is a ``deepseek-*`` or a ``claude-*`` model (#871). Those resolve their
    own keys inside ``call_gemini_text``, so no Gemini key is needed or probed. An empty ``--model``
    means the Gemini default.
    """
    part_1 = (model or "").strip()
    part_2 = (part_2_model or "").strip() or part_1
    own_key = ("deepseek", "claude-")
    return part_1.startswith(own_key) and part_2.startswith(own_key)


def _analysis_tier(args: Any) -> str:
    raw = str(getattr(args, "analysis_tier", None) or "light").strip().lower()
    return "full" if raw == "full" else "light"


def _with_tier_suffix(path: Path, tier: str) -> Path:
    """Full-tier artifacts use ``*_full.json`` / ``*_full.md`` so light files stay intact."""
    if tier != "full":
        return path
    if path.stem.endswith("_full"):
        return path
    return path.with_name(f"{path.stem}_full{path.suffix}")

from llm.claude.text_client import ClaudePromptTooLongError, ClaudeTruncatedError
from llm.gemini.agenda_presenter_hints import (
    enrich_uncontested_media_anchors,
    format_agenda_presenter_hints_block,
    segment_agenda_blocks,
)
from llm.gemini.browser_policy_analysis import (
    DEFAULT_JURISDICTION_ID,
    DEFAULT_PROMPT_PART_1,
    DEFAULT_PROMPT_PART_2,
    VideoRow,
    _database_url,
    _normalize_part1_analysis,
    _part1_json_ok,
    _split_gemini_documents,
    _write_diagrams_md,
    _write_manifest,
    build_part2_message,
    build_user_message,
    fetch_videos,
)
from llm.gemini.diarize_postprocess import (
    diarize_audio_whisperx,
    format_diarized_transcript,
    merge_caption_speakers,
)
from llm.gemini.genai_text_client import (
    BILLING_EXHAUSTED_EXIT_CODE,
    BILLING_EXHAUSTED_MESSAGE,
    GeminiBillingExhausted,
    GenAIDailyQuotaGiveUp,
    GenAIModelUnavailableGiveUp,
    GenAIServerOverloadGiveUp,
    GenAITransientGiveUp,
    call_gemini_text,
    default_flash_lite_model,
    ensure_valid_gemini_api_key,
)
from llm.gemini.part1_outcome import (
    PARSE_ERROR,
    apply_note,
    classify_part1,
    coerce_part1_root,
    parse_model_json,
)
from llm.gemini.speaker_hints import (
    format_speaker_hints_block,
    known_speaker_names,
    label_segments_from_contacts,
    load_contacts_bundle,
)
from llm.gemini.tier_names import analysis_file_usable as _analysis_file_usable
from llm.gemini.tier_names import meta_with_tier_suffix as _meta_with_tier_suffix
from llm.gemini.transcript_cache_paths import (
    _sanitize_audio_title,
    analysis_cache_path,
    ensure_jurisdiction_layout,
    jurisdiction_root,
    load_local_transcript_payload,
    meta_path_for_analysis,
    report_cache_path,
    report_path_for_analysis,
    resolve_analysis_path,
    resolve_transcript_cache_path,
    run_diagrams_path,
    run_meta_path,
    transcript_cache_path,
)
from llm.gemini.transcript_fetch import fetch_youtube_transcript
from llm.prompt_version import prompt_file_sha256
from llm.tracing import meeting_trace, with_trace_id
from llm.tracing import span as trace_span
from llm.usage.calls import llm_call_context
from llm.usage.gpu import gpu_run

DEFAULT_OUTPUT_DIR = _REPO_ROOT / "data" / "cache" / "gemini_transcript_policy"
DEFAULT_YOUTUBE_AUDIO_ROOT = _REPO_ROOT / "data" / "cache" / "youtube_audio"


def coalesce_part1_analysis(data: Any) -> dict[str, Any]:
    """
    Use top-level Part 1 JSON, or hoist ``parsed_fragment`` from a parse-error stub.

    Gemini often wraps JSON in markdown fences; the model may also return ``meeting`` with
    empty ``decisions[]`` for promos or bad captions (still usable for a thin Part 2 report).
    """
    if not isinstance(data, dict):
        return {}
    if isinstance(data.get("meeting"), dict):
        return data
    frag = data.get("parsed_fragment")
    if isinstance(frag, dict) and isinstance(frag.get("meeting"), dict):
        out = dict(frag)
        for key in ("_error", "document1_excerpt"):
            if data.get(key) and not out.get(key):
                out[key] = data[key]
        return out
    excerpt = data.get("document1_excerpt")
    if isinstance(excerpt, str) and excerpt.strip():
        from llm.gemini.genai_text_client import extract_json_from_model_text

        recovered = extract_json_from_model_text(excerpt)
        if isinstance(recovered, dict) and isinstance(recovered.get("meeting"), dict):
            return recovered
    return data


def analysis_ready_for_part2(data: Any) -> bool:
    """True when Part 2 can run (needs ``meeting``; decisions may be empty)."""
    co = coalesce_part1_analysis(data)
    return isinstance(co, dict) and isinstance(co.get("meeting"), dict)


def _policy_state_code(args: argparse.Namespace) -> str | None:
    return (getattr(args, "state", None) or "").strip().upper() or None

# City of Tuscaloosa @TuscaloosaCityAL — matches download_tuscaloosa_city_meeting_audio.py
TUSCALOOSA_CHANNEL_ID = "UC74dczS0B3MhDhUHp2ZGRPA"
TUSCALOOSA_CHANNEL_TITLE = "City of Tuscaloosa"
TUSCALOOSA_STATE = "AL"


def tuscaloosa_youtube_audio_dir(
    audio_root: Path = DEFAULT_YOUTUBE_AUDIO_ROOT,
) -> Path:
    """``…/youtube_audio/al/city_of_tuscaloosa_uc74dczs0b3mhdhuhp2zgrpa`` (117+ Opus files)."""
    from scrapers.youtube.download_audio_to_drive import channel_cache_dir_name

    dir_name = channel_cache_dir_name(TUSCALOOSA_CHANNEL_TITLE, TUSCALOOSA_CHANNEL_ID)
    return audio_root / TUSCALOOSA_STATE.lower() / dir_name


def resolve_scrape_cache_dir(
    jurisdiction_id: str,
    *,
    state: str = "AL",
    repo_root: Path | None = None,
    explicit: Path | None = None,
) -> Path:
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    from llm.gemini.transcript_cache_paths import cache_type_segment

    root = repo_root or _REPO_ROOT
    st = (state or "AL").strip().upper()
    jid = (jurisdiction_id or "").strip()
    segment = cache_type_segment(jid)
    return root / "data/cache/scraped_meetings" / st / segment / jid


def find_local_audio(
    video_id: str,
    *,
    audio_root: Path,
    title: str | None = None,
    event_date: str | None = None,
    search_dirs: list[Path] | None = None,
) -> Path | None:
    """
    Resolve local Opus/MP3 for a YouTube row.

    Tuscaloosa downloads use ``YYYY-MM-DD_<sanitized title>.opus`` under the channel
    folder (not ``<video_id>.opus``). Pass ``title`` / ``event_date`` from transcript JSON
    or bronze, or set ``search_dirs`` to ``tuscaloosa_youtube_audio_dir()``.
    """
    vid = (video_id or "").strip()
    roots: list[Path] = []
    for d in search_dirs or []:
        p = Path(d)
        if p.is_dir():
            roots.append(p)
    if not roots:
        roots = [audio_root]

    def _glob(root: Path, pattern: str) -> list[Path]:
        if root == audio_root:
            return [p for p in root.rglob(pattern) if p.is_file()]
        return [p for p in root.glob(pattern) if p.is_file()]

    safe_title = _sanitize_audio_title(title or "")
    ed = (event_date or "").strip()[:10] if event_date else ""

    for root in roots:
        if safe_title and ed:
            exact = root / f"{ed}_{safe_title}.opus"
            if exact.is_file():
                return exact
        if safe_title:
            hits = _glob(root, f"*{safe_title}.opus")
            if hits:
                if ed:
                    dated = [h for h in hits if ed in h.name]
                    if dated:
                        return min(dated, key=lambda p: len(p.name))
                return min(hits, key=lambda p: len(p.name))

    if not vid:
        return None
    patterns = (f"{vid}.opus", f"{vid}.mp3", f"{vid}.m4a", f"{vid}.webm", f"*{vid}*.opus")
    for root in roots:
        for pat in patterns:
            for hit in _glob(root, pat):
                return hit
    return None


def resolve_audio_path(
    video: VideoRow,
    *,
    audio_root: Path,
    explicit: Path | None = None,
) -> Path | None:
    if explicit is not None and explicit.is_file():
        return explicit
    rel = (video.audio_file_path or "").strip()
    if rel:
        candidate = audio_root / rel
        if candidate.is_file():
            return candidate
    return find_local_audio(
        video.video_id,
        audio_root=audio_root,
        title=video.title,
        event_date=str(video.event_date) if video.event_date else None,
    )


def load_speaker_context(
    args: argparse.Namespace,
    jurisdiction_id: str,
) -> tuple[str, list[dict[str, str]]]:
    if args.no_speaker_hints:
        return "", []
    cache_dir = resolve_scrape_cache_dir(
        jurisdiction_id,
        state=args.state,
        explicit=Path(args.scraped_cache_dir) if args.scraped_cache_dir else None,
    )
    try:
        bundle = load_contacts_bundle(cache_dir)
        logger.info("Loaded speaker hints from {}", cache_dir)
        return format_speaker_hints_block(bundle), known_speaker_names(bundle)
    except FileNotFoundError as exc:
        logger.warning("{}", exc)
        return "", []


def inject_transcript_into_prompt(prompt_text: str, transcript_block: str) -> str:
    block = transcript_block.strip()
    if re.search(r"<transcript>.*?</transcript>", prompt_text, flags=re.DOTALL | re.IGNORECASE):
        return re.sub(
            r"<transcript>.*?</transcript>",
            f"<transcript>\n{block}\n</transcript>",
            prompt_text,
            count=1,
            flags=re.DOTALL | re.IGNORECASE,
        ).strip()
    return f"{prompt_text.strip()}\n\n<transcript>\n{block}\n</transcript>"


_TRANSCRIPT_SLOT_RE = re.compile(r"<transcript>.*?</transcript>", re.DOTALL | re.IGNORECASE)


def build_cacheable_part1_message(
    prompt_text: str,
    transcript_block: str,
    video: VideoRow,
    *,
    task_line: str | None = None,
) -> str:
    """The Part 1 user turn with everything fixed first, so calls share a prefix (#263).

    ``build_user_message`` puts the per-video MEDIA CONTEXT block ahead of the
    policy prompt, so no two calls start with the same text and Gemini's implicit
    caching (a discount on a prefix it has seen recently) never applies to the
    ~32 KB of instructions every call repeats. Here the order is: the prompt up to
    its ``<transcript>`` slot (identical for every video), then MEDIA CONTEXT, then
    the transcript, then anything the prompt had after the slot. The model reads
    the same three parts; only their order changes.
    """
    prompt = prompt_text.strip()
    slot = _TRANSCRIPT_SLOT_RE.search(prompt)
    head = prompt[: slot.start()].rstrip() if slot else prompt
    tail = prompt[slot.end() :].strip() if slot else ""
    # build_user_message("") is the MEDIA CONTEXT block alone.
    media_block = build_user_message("", video, task_line=task_line).strip()
    parts = [head, media_block, f"<transcript>\n{transcript_block.strip()}\n</transcript>"]
    if tail:
        parts.append(tail)
    return "\n\n".join(parts)


def _thinking_level_arg(args: argparse.Namespace) -> str | None:
    """``--thinking-level`` as the client takes it: ``default`` means the model's own
    level (``None``). Args built without the flag get ``lowest`` (#336)."""
    value = (getattr(args, "thinking_level", "lowest") or "").strip().lower()
    return None if value in ("", "default") else value


def _thinking_budget_arg(args: argparse.Namespace) -> int | None:
    """``--thinking-budget`` as the client takes it: a negative value means the model's default."""
    value = getattr(args, "thinking_budget", 0)
    if value is None or int(value) < 0:
        return None
    return int(value)


def build_transcript_block(
    *,
    speaker_hints: str,
    segments: list[dict[str, Any]],
    source_note: str,
    agenda_hints: str = "",
    agenda_legislation_hints: str = "",
    document_text: str = "",
) -> str:
    body = format_diarized_transcript(segments)
    parts = [speaker_hints]
    if agenda_hints.strip():
        parts.append(agenda_hints.strip())
    if agenda_legislation_hints.strip():
        parts.append(agenda_legislation_hints.strip())
    if document_text.strip():
        # The scraped official record (agenda/minutes PDFs). Supporting context
        # for the transcript — carries dollar amounts, item numbers, staff
        # recommendations, and vote detail the spoken transcript may only allude
        # to. Decisions still come from the meeting; use this to fill specifics.
        parts.append(
            "=== OFFICIAL MEETING RECORD (agenda/minutes, supporting context) ===\n"
            f"{document_text.strip()}\n"
        )
    parts.append(f"=== TRANSCRIPT SOURCE ===\n{source_note}\n\n=== TRANSCRIPT ===\n{body}\n")
    return "\n".join(parts)


def save_transcript_policy_output(
    output_dir: Path,
    video: VideoRow,
    *,
    model: str,
    response_text: str,
    prompt_path: Path,
    transcript_meta: dict[str, Any],
    geocode_places: bool = False,
    agenda_blocks: list[dict[str, Any]] | None = None,
    enrich_legislation: bool = True,
    persist_bronze: bool = False,
    database_url: str | None = None,
    state_code: str | None = None,
    record_db_events: bool = False,
    defer_report_event: bool = False,
    usage: dict[str, Any] | None = None,
    generation_source: str = "ai_studio_api",
    pipeline: str = "transcript_flash_lite",
    extra_meta: dict[str, Any] | None = None,
    analysis_tier: str = "light",
) -> Path:
    """Write one Part 1 answer (analysis JSON, report, meta, manifest, bronze stamps).

    ``generation_source`` / ``pipeline`` say where the answer came from (the Colab Gemma import passes
    ``colab_hf``); ``extra_meta`` adds keys to the meta (model, backend, quantization, GPU, ...) and may set
    ``prompt_sha256`` to the hash of the prompt the answer was made with (#511).
    ``analysis_tier`` (``light``|``full``) chooses stamp columns and ``*_full`` filenames (#755)."""
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    jid = video.jurisdiction_id
    geo = {
        "state_code": state_code,
        "channel_id": getattr(video, "channel_id", None),
        "video_id": video.video_id,
    }
    jid_root = jurisdiction_root(output_dir, jid, **geo)
    ensure_jurisdiction_layout(jid_root)
    title = video.title or ""
    event_date = video.event_date
    prompt_name = prompt_path.stem
    prompt_hash = prompt_file_sha256(prompt_path)
    rel = lambda p: str(p.relative_to(_REPO_ROOT))
    tier = "full" if (analysis_tier or "light").strip().lower() == "full" else "light"

    analysis_path = _with_tier_suffix(
        analysis_cache_path(output_dir, jid, title=title, event_date=event_date, **geo),
        tier,
    )
    report_md_path = _with_tier_suffix(
        report_cache_path(output_dir, jid, title=title, event_date=event_date, **geo),
        tier,
    )
    meta_path = _meta_with_tier_suffix(
        run_meta_path(output_dir, jid, title=title, event_date=event_date, **geo), tier
    )
    diagrams_md_path = run_diagrams_path(
        output_dir, jid, title=title, event_date=event_date, **geo
    )

    parsed, markdown_docs = _split_gemini_documents(response_text)
    root = coerce_part1_root(parsed) if parsed is not None else None
    truncated = bool(extra_meta and extra_meta.get("provider_truncated"))
    if not isinstance(root, dict) or not isinstance(root.get("meeting"), dict):
        # Fences, a top-level list, braces in strings, small slips, or a reply cut off at the cap (#1574).
        reply = parse_model_json(response_text)
        reply_root = coerce_part1_root(reply.obj)
        if reply.truncated:
            root, truncated = reply_root, True
        elif isinstance(reply_root, dict) and (
            isinstance(reply_root.get("meeting"), dict) or not isinstance(root, dict)
        ):
            root = reply_root
    outcome = classify_part1(root, response_text=response_text, truncated=truncated)
    if (
        outcome.kind == "not_a_meeting"
        and extra_meta
        and extra_meta.get("chunked", {}).get("failed_part")
    ):
        # A verdict about a single fragment cannot exclude the whole recording.
        outcome = classify_part1(None, response_text=response_text)

    if outcome.analyzed:
        analysis_payload = apply_note(_normalize_part1_analysis(outcome.root, video=video), outcome.note)
        if outcome.kind == "no_items":
            # A meeting with nothing to extract is a result, not a failure (#1574).
            analysis_payload["_no_items"] = True
        analysis_payload = enrich_uncontested_media_anchors(
            analysis_payload,
            video_url=video.video_url or "",
        )
        from llm.gemini.meeting_date_qa import qa_recorded_video_meeting_date

        analysis_payload, date_warnings = qa_recorded_video_meeting_date(
            analysis_payload,
            video_id=video.video_id,
            title=title,
            published_at=getattr(video, "published_at", None),
        )
        for w in date_warnings:
            logger.warning(w)
        if enrich_legislation:
            from llm.gemini.legislation_analysis import enrich_part1_legislation

            analysis_payload = enrich_part1_legislation(
                analysis_payload, agenda_blocks=agenda_blocks
            )
        if geocode_places:
            from llm.gemini.enrich_analysis_places import enrich_places_in_analysis

            analysis_payload = enrich_places_in_analysis(
                analysis_payload,
                jurisdiction_id=jid,
                geocode=True,
            )
        if extra_meta and extra_meta.get("chunked"):
            analysis_payload["_chunked"] = extra_meta["chunked"]
        json_parsed = True
    elif outcome.kind == "not_a_meeting" and isinstance(outcome.root, dict) and isinstance(
        outcome.root.get("meeting"), dict
    ):
        analysis_payload = _normalize_part1_analysis(outcome.root, video=video)
        analysis_payload["_error"] = str(outcome.error)[:2000]
        json_parsed = False
    else:
        analysis_payload = {
            "video_id": video.video_id,
            "_error": outcome.error or PARSE_ERROR,
            "document1_excerpt": response_text[:4000],
            "parsed_fragment": None if outcome.kind == "truncated" else parsed,
            **({"_truncated": True, **outcome.extra} if outcome.kind == "truncated" else {}),
        }
        json_parsed = False
        # Keep the whole reply so it can be re-parsed later without a new call (#1574).
        try:
            raw_path = meta_path.with_name(meta_path.name.replace(".meta.json", "") + ".response.txt")
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            raw_path.write_text(response_text, encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not save the raw reply for {}: {}", video.video_id, exc)

    analysis_path.write_text(
        json.dumps(analysis_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if record_db_events:
        analysis_error = analysis_payload.get("_error") if isinstance(analysis_payload, dict) else None
        _record_policy_event_safe(
            video.video_id,
            stage="analysis",
            ok=not analysis_error,
            path=analysis_path,
            error=str(analysis_error) if analysis_error else None,
            database_url=database_url,
            tier=tier,
        )
        # Non-meeting uploads (promos, news segments, etc.) must not stay searchable. Only the
        # explicit structured "not a meeting" verdict does this: a parse failure, a cut-off answer, a
        # caveat or an empty meeting never wipes the transcript (#1574).
        if outcome.kind == "not_a_meeting" and (outcome.root or {}).get("_not_a_meeting") is True:
            db_url = database_url or _database_url(None)
            if db_url:
                try:
                    from llm.gemini.persist_policy_analysis_bronze import (
                        resolve_event_id_for_video,
                    )
                    from llm.gemini.policy_exclusions import (
                        write_bronze_policy_exclusion,
                    )

                    write_bronze_policy_exclusion(
                        db_url,
                        event_id=resolve_event_id_for_video(db_url, video.video_id) or 0,
                        video_id=video.video_id,
                        reason="non_meeting",
                    )
                except Exception as exc:  # noqa: BLE001 - non-fatal bronze exclusion tracking
                    logger.warning(
                        "Could not mark bronze transcript excluded for {}: {}",
                        video.video_id,
                        exc,
                    )

    if persist_bronze and json_parsed and not analysis_payload.get("_error"):
        from llm.gemini.persist_policy_analysis_bronze import (
            persist_policy_analysis_bronze,
            resolve_event_id_for_video,
        )

        db_url = database_url or _database_url(None)
        event_id = resolve_event_id_for_video(db_url, video.video_id)
        if event_id:
            persist_policy_analysis_bronze(
                analysis_payload,
                video_id=video.video_id,
                source_event_id=event_id,
                source_ai_model=model,
                database_url_override=db_url,
                analysis_cache_path=str(analysis_path.resolve()),
            )
        else:
            logger.warning(
                "persist-bronze skipped for {} — no bronze.bronze_event_youtube row",
                video.video_id,
            )

    report_body = markdown_docs[0] if markdown_docs else ""
    if report_body:
        report_md_path.write_text(report_body + "\n", encoding="utf-8")
    else:
        report_md_path.write_text(
            "# Report unavailable\n\n"
            "Part 1 JSON-only run; use ``policy_analysis_part_2`` separately if needed.\n",
            encoding="utf-8",
        )

    # A Part 1-only run asks for no report, so a missing one is not a report failure (#1570):
    # stamp the report only when this answer carried one, on this answer's tier.
    if record_db_events and not defer_report_event and report_body:
        _record_policy_event_safe(
            video.video_id,
            stage="report",
            ok=True,
            path=report_md_path,
            database_url=database_url,
            tier=tier,
        )

    has_diagrams = False
    if json_parsed and isinstance(analysis_payload, dict):
        has_diagrams = _write_diagrams_md(analysis_payload, diagrams_md_path)

    tx_path = resolve_transcript_cache_path(
        jid_root,
        video_id=video.video_id,
        title=title,
        event_date=event_date,
    )
    files: dict[str, str] = {
        "meta_json": rel(meta_path),
        "analysis_json": rel(analysis_path),
        "report_md": rel(report_md_path),
        "transcript_json": rel(tx_path) if tx_path else "",
    }
    if has_diagrams:
        files["diagrams_md"] = rel(diagrams_md_path)

    meta_payload: dict[str, Any] = {
        "video_id": video.video_id,
        "video_url": video.video_url,
        "title": video.title,
        "jurisdiction_id": video.jurisdiction_id,
        "prompt_name": prompt_name,
        "prompt_file": str(prompt_path.relative_to(_REPO_ROOT)),
        # Content hash of the prompt used, so each analysis shows which wording made it.
        "prompt_sha256": prompt_hash,
        "gemini_model": model,
        # light or full, so the loader can check a file against its own metadata (#796).
        "analysis_tier": tier,
        "generation_source": generation_source,
        "pipeline": pipeline,
        "generated_at": ts,
        "response_chars": len(response_text),
        # Token counts, latency and attempts as the API reported them (#262);
        # null when the call's usage was not captured.
        "usage": usage,
        "json_parsed": json_parsed,
        "has_diagrams_md": has_diagrams,
        "transcript": transcript_meta,
        "files": files,
    }
    if extra_meta:
        # Never let extra keys replace what the run wrote about its files and transcript.
        meta_payload.update({k: v for k, v in extra_meta.items() if k not in ("files", "transcript")})
    meta_path.write_text(
        json.dumps(meta_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    manifest_record = {
        "video_id": video.video_id,
        "video_url": video.video_url,
        "title": video.title,
        "prompt_name": prompt_name,
        "gemini_model": model,
        "generation_source": generation_source,
        "pipeline": pipeline,
        "generated_at": ts,
        "json_parsed": json_parsed,
        "files": files,
    }
    _write_manifest(jid_root, manifest_record)
    logger.info("Wrote {}", analysis_path)
    return analysis_path


def _recording_title_for_analysis(analysis_path: Path | None) -> str:
    if analysis_path is None:
        return ""
    meta_path = meta_path_for_analysis(analysis_path)
    if not meta_path.is_file():
        return ""
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return ""
    title = meta.get("title")
    if title:
        return str(title).strip()
    transcript = meta.get("transcript")
    if isinstance(transcript, dict) and transcript.get("title"):
        return str(transcript["title"]).strip()
    return ""


def generate_part2_markdown(
    analysis: dict[str, Any],
    args: argparse.Namespace,
    api_key: str,
    *,
    analysis_path: Path | None = None,
) -> str:
    """Resident-facing Markdown via ``policy_analysis_part_2.md`` + Part 1 JSON."""
    prompt_path = Path(args.prompt_part_2).resolve()
    user_message = build_part2_message(
        prompt_path.read_text(encoding="utf-8"),
        analysis,
        recording_title=_recording_title_for_analysis(analysis_path),
    )
    model = (args.part_2_model or args.model or default_flash_lite_model()).strip()
    logger.info("Part 2: calling {} ({} chars in)", model, len(user_message))
    with llm_call_context(
        stage="part2",
        video_id=_video_id_from_analysis_path(analysis_path) if analysis_path else None,
        jurisdiction_id=getattr(args, "jurisdiction_id", None),
    ):
        result = call_gemini_text(
            api_key=api_key,
            model=model,
            user_text=user_message,
            system_instruction=args.system_instruction,
            temperature=args.temperature,
            max_output_tokens=args.max_output_tokens,
            # Part 2 rewrites Part 1's JSON as Markdown: no thinking needed, and
            # no JSON mode (the output is a report).
            thinking_budget=_thinking_budget_arg(args),
            thinking_level=_thinking_level_arg(args),
        )
    return result.text.strip()


def write_part2_report(
    analysis_path: Path,
    markdown: str,
    *,
    validate_mermaid: bool = True,
) -> Path:
    from llm.gemini.mermaid_diagrams import repair_mermaid_fences_in_markdown
    from llm.gemini.part2_report_normalize import strip_one_big_thing_lines

    report_path = report_path_for_analysis(analysis_path)
    body = strip_one_big_thing_lines(repair_mermaid_fences_in_markdown(markdown))
    report_path.write_text(body + "\n", encoding="utf-8")
    logger.info("Wrote {}", report_path)
    if validate_mermaid:
        _log_mermaid_validation(report_path, body)
    return report_path


def _log_mermaid_validation(report_path: Path, body: str) -> None:
    try:
        from llm.gemini.mermaid_validate import (
            format_report,
            validate_markdown_text,
            write_errors_sidecar,
        )
    except ImportError:
        return
    try:
        report = validate_markdown_text(body, path=report_path)
    except RuntimeError as exc:
        logger.warning("Mermaid validation skipped for {}: {}", report_path.name, exc)
        return
    sidecar = report_path.with_name(report_path.stem + ".mermaid-errors.json")
    if report.ok:
        if sidecar.is_file():
            sidecar.unlink()
        logger.info("Mermaid OK ({} diagram(s)) {}", report.fence_count, report_path.name)
        return
    logger.warning("Mermaid validation failed for {}:\n{}", report_path.name, format_report(report))
    write_errors_sidecar(report, sidecar)
    logger.info("Wrote {}", sidecar)


def run_part2_for_analysis_file(
    analysis_path: Path,
    args: argparse.Namespace,
    api_key: str,
) -> Path | None:
    try:
        data = json.loads(analysis_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.error("Skipping {} — unreadable: {}", analysis_path.name, exc)
        return None
    if not analysis_ready_for_part2(data):
        logger.error("Skipping {} — not valid Part 1 JSON", analysis_path.name)
        return None
    data = coalesce_part1_analysis(data)
    if data.get("_error") or not _part1_json_ok(data):
        logger.warning(
            "Part 1 {} sparse or _error (continuing Part 2): {}",
            analysis_path.name,
            str(data.get("_error") or "no decisions[]")[:240],
        )
    markdown = generate_part2_markdown(data, args, api_key, analysis_path=analysis_path)
    report_path = write_part2_report(
        analysis_path,
        markdown,
        validate_mermaid=not getattr(args, "no_validate_mermaid", False),
    )
    if _db_events_enabled(args):
        _record_policy_event_safe(
            _video_id_from_analysis_path(analysis_path),
            stage="report",
            ok=True,
            path=report_path,
            tier=_analysis_tier(args),
        )
    return report_path


def _video_id_from_analysis_path(path: Path) -> str:
    """Best-effort YouTube id from filename or Part 1 JSON."""
    from llm.gemini.transcript_cache_paths import video_id_from_analysis

    m = re.search(r"_([A-Za-z0-9_-]{11})_", path.name)
    if m:
        return m.group(1)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return video_id_from_analysis(data) if isinstance(data, dict) else ""
    except (json.JSONDecodeError, OSError):
        return ""


def _dedupe_latest_analysis_per_video(paths: list[Path]) -> list[Path]:
    """Keep newest file per video id (paths should be sorted newest-first)."""
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        vid = _video_id_from_analysis_path(path)
        key = vid or path.name
        if key in seen:
            logger.info("Skipping older duplicate analysis for {}: {}", vid or "?", path.name)
            continue
        seen.add(key)
        out.append(path)
    return out


def run_part2_only_batch(args: argparse.Namespace, api_key: str) -> None:
    """Generate Part 2 reports from existing Part 1 analysis JSON."""
    from llm.gemini.transcript_cache_paths import iter_analysis_files

    jurisdiction_id = (args.jurisdiction_id or DEFAULT_JURISDICTION_ID).strip()
    cache_dir = Path(args.output_dir).resolve()
    state_code = _policy_state_code(args)
    folder = jurisdiction_root(cache_dir, jurisdiction_id, state_code=state_code)
    if not folder.is_dir():
        raise SystemExit(f"No output folder: {folder}")

    paths = iter_analysis_files(cache_dir, jurisdiction_id, state_code=state_code)
    tier = _analysis_tier(args)
    # Full reports only from *_full.json; light reports skip those.
    if tier == "full":
        paths = [p for p in paths if p.stem.endswith("_full")]
    else:
        paths = [p for p in paths if not p.stem.endswith("_full")]
    video_filter = (args.video_id or "").strip()
    if video_filter:
        from llm.gemini.transcript_cache_paths import resolve_analysis_path

        one = resolve_analysis_path(
            cache_dir, jurisdiction_id, video_id=video_filter, state_code=state_code
        )
        if one is not None:
            one = _with_tier_suffix(one, tier)
            paths = [one] if one.is_file() else []
        else:
            paths = [p for p in paths if _video_id_from_analysis_path(p) == video_filter]
    if getattr(args, "latest_only", True):
        paths = _dedupe_latest_analysis_per_video(paths)
    days = getattr(args, "days", None)
    if days and not video_filter:
        # Last N days (#2988): keep only reports for videos dated in the window; --limit still caps them.
        from llm.gemini.browser_policy_analysis import fetch_video_ids_within_days

        in_window = fetch_video_ids_within_days(
            _database_url(args.database_url or None), jurisdiction_id, int(days)
        )
        paths = [p for p in paths if _video_id_from_analysis_path(p) in in_window]
    if not paths:
        raise SystemExit(f"No analysis JSON under {folder} (check 02_analysis/ or legacy flat files)")

    # A report already on disk was already billed: skip it, and let --limit count only
    # the files that still need one, so each run makes progress (#1634).
    if not getattr(args, "force_reports", False):
        todo: list[Path] = []
        for p in paths:
            rp = report_path_for_analysis(p)
            if rp.is_file() and rp.stat().st_size > 0:
                logger.info("Skip {}: report exists", p.name)
            else:
                todo.append(p)
        paths = todo
    if args.limit is not None:
        paths = paths[: int(args.limit)]

    if not paths:
        logger.info("Part 2 only: nothing to do under {} (every report exists)", folder)
        return

    if getattr(args, "dry_run", False):
        # List what a real run would report on; no model call, no file written (#3021).
        print(
            f"Dry run: Part 2 only (tier={tier}) would report on {len(paths)} analysis file(s)"
        )
        for i, path in enumerate(paths, 1):
            vid = _video_id_from_analysis_path(path) or "?"
            print(f"{i:3}. {vid}  {path}")
            print(f"     report file: {report_path_for_analysis(path)}")
        return

    logger.info("Part 2 only (tier={}): {} analysis file(s)", tier, len(paths))
    for i, path in enumerate(paths, 1):
        logger.info("[{}/{}] {}", i, len(paths), path.name)
        try:
            run_part2_for_analysis_file(path, args, api_key)
        except GenAITransientGiveUp as exc:
            # Google-side network flake — never fatal, even with --stop-on-error.
            logger.warning("Skip {} — transient infra give-up: {}", path.name, exc)
            if _db_events_enabled(args):
                _record_policy_event_safe(
                    _video_id_from_analysis_path(path),
                    stage="report",
                    ok=False,
                    error=str(exc),
                    tier=tier,
                )
            continue
        except ClaudePromptTooLongError as exc:
            # Not sent: the transcript is over the long-prompt price tier (#871). Never fatal.
            logger.warning("Skip {} — {}", path.name, exc)
            if _db_events_enabled(args):
                _record_policy_event_safe(
                    _video_id_from_analysis_path(path),
                    stage="report",
                    ok=False,
                    error=str(exc),
                    tier=tier,
                )
            continue
        except Exception as exc:
            logger.exception("Part 2 failed for {}: {}", path.name, exc)
            if _db_events_enabled(args):
                _record_policy_event_safe(
                    _video_id_from_analysis_path(path),
                    stage="report",
                    ok=False,
                    error=str(exc),
                    tier=tier,
                )
            if args.stop_on_error:
                raise


PART1_TASK_LINE = (
    "Analyze the meeting from the <transcript> block only. "
    "Do not assume you can watch video; use MEDIA CONTEXT for metadata only. "
    "Extract all addresses and named sites into places[] and cross-link place_refs "
    "on every decisions[] and uncontested_items[] row."
)


@dataclass
class Part1Request:
    """One video's Part 1 request, and what saving its response needs.

    The interactive pipeline builds one, calls the model and saves in one go.
    The Batch API runner (``llm.gemini.batch_backlog``, #264) builds one at
    submit time, writes it beside the job (``to_json``) and reads it back when
    the job's results arrive (``from_json``).
    """

    video: VideoRow
    model: str
    user_message: str
    prompt_path: Path
    transcript_block: str
    transcript_meta: dict[str, Any]
    agenda_blocks: list[dict[str, Any]]
    state_code: str | None
    out_dir: Path

    def to_json(self) -> dict[str, Any]:
        video = asdict(self.video)
        if video.get("last_updated") is not None:
            video["last_updated"] = video["last_updated"].isoformat()
        return {
            "video": video,
            "model": self.model,
            "user_message": self.user_message,
            "prompt_path": str(self.prompt_path),
            "transcript_block": self.transcript_block,
            "transcript_meta": self.transcript_meta,
            "agenda_blocks": self.agenda_blocks,
            "state_code": self.state_code,
            "out_dir": str(self.out_dir),
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Part1Request:
        video = dict(data["video"])
        if video.get("last_updated"):
            video["last_updated"] = datetime.fromisoformat(video["last_updated"])
        return cls(
            video=VideoRow(**video),
            model=data["model"],
            user_message=data["user_message"],
            prompt_path=Path(data["prompt_path"]),
            transcript_block=data["transcript_block"],
            transcript_meta=data["transcript_meta"],
            agenda_blocks=data.get("agenda_blocks") or [],
            state_code=data.get("state_code"),
            out_dir=Path(data["out_dir"]),
        )


def prepare_part1_request(
    video: VideoRow,
    args: argparse.Namespace,
    *,
    speaker_hints: str,
    known: list[dict[str, str]],
    build_message: bool = True,
) -> Part1Request | None:
    """Everything up to the model call for one video: transcript, hints, the
    official-record context and the Part 1 message. ``None`` means skip the video
    (no transcript or no audio; the reason is logged). ``build_message=False``
    leaves the prompt unread and the message empty (``--transcript-only``)."""
    video_id = video.video_id.strip()
    jurisdiction_id = video.jurisdiction_id
    state_code = _policy_state_code(args)
    explicit_audio = Path(args.audio_path).expanduser().resolve() if args.audio_path else None
    out_dir = Path(args.output_dir).resolve()
    cache_folder = jurisdiction_root(out_dir, jurisdiction_id, state_code=state_code)

    yt: dict[str, Any] = {}
    source_parts: list[str] = []

    def _load_local_transcript(
        local_path: Path, local_payload: dict[str, Any]
    ) -> tuple[dict[str, Any], list[str]] | None:
        local_yt = dict(local_payload.get("youtube") or local_payload)
        if not local_yt.get("segments"):
            return None
        logger.info("Using local transcript {}", local_path)
        return local_yt, [f"local_transcript_cache ({local_path.name})"]

    def _merge_video_metadata(local_payload: dict[str, Any]) -> VideoRow:
        # replace() keeps every other field (channel, jurisdiction name and state, ...).
        if video.title is None and local_payload.get("title"):
            return replace(
                video,
                video_url=video.video_url or local_payload.get("video_url") or "",
                title=local_payload.get("title"),
                event_date=local_payload.get("event_date") or video.event_date,
            )
        return video

    cached_local = load_local_transcript_payload(
        out_dir,
        jurisdiction_id,
        video_id=video_id,
        title=video.title or "",
        event_date=video.event_date,
        state_code=state_code,
        channel_id=getattr(video, "channel_id", None),
    )

    # Primary source: the warehouse. bronze_event_youtube_transcript holds the
    # caption text (segments[] JSONB, {HH:MM:SS}-timed caption_text_timed, or
    # raw_text). Fall back to the on-disk cache / live YouTube captions only when
    # the DB has no usable row. Opt out with --no-db-transcript.
    if getattr(args, "use_db_transcript", True) and not source_parts:
        from llm.gemini.transcript_db import fetch_db_transcript

        try:
            db_yt = fetch_db_transcript(
                _database_url(getattr(args, "database_url", None) or None),
                video_id,
            )
        except Exception as exc:  # noqa: BLE001 - DB hiccup must not abort the run
            logger.warning("DB transcript lookup failed for {}: {}", video_id, exc)
            db_yt = None
        if db_yt is not None:
            yt = db_yt
            source_parts = [db_yt["transcript_source"]]

    if not source_parts and cached_local is not None:
        local_path, local_payload = cached_local
        loaded = _load_local_transcript(local_path, local_payload)
        if loaded is not None:
            yt, source_parts = loaded
            video = _merge_video_metadata(local_payload)
        else:
            logger.warning(
                "Local cache for {} has no segments ({}); trying YouTube captions",
                video_id,
                local_path.name,
            )

    if not source_parts:
        try:
            yt = fetch_youtube_transcript(video_id, languages=args.transcript_languages)
            source_parts = [
                f"youtube_captions ({yt.get('language')}, auto={yt.get('is_auto_generated')})"
            ]
            if args.use_local_transcript:
                logger.info(
                    "Fetched YouTube captions for {} (no usable file in {})",
                    video_id,
                    cache_folder,
                )
        except Exception as exc:
            if cached_local is not None and "IpBlocked" in type(exc).__name__:
                local_path, local_payload = cached_local
                loaded = _load_local_transcript(local_path, local_payload)
                if loaded is None:
                    logger.error(
                        "Skipping {} — YouTube IpBlocked and local cache has no segments: {}",
                        video_id,
                        local_path.name,
                    )
                    return None
                yt, source_parts = loaded
                video = _merge_video_metadata(local_payload)
                logger.warning(
                    "YouTube IpBlocked for {}; using local cache {}",
                    video_id,
                    local_path.name,
                )
            elif args.use_local_transcript and not source_parts:
                logger.error(
                    "Skipping {} — no local transcript in {} and YouTube fetch failed: {}",
                    video_id,
                    cache_folder,
                    exc,
                )
                return None
            else:
                raise

    segments: list[dict[str, Any]] = list(yt.get("segments") or [])
    if known and not args.diarize:
        label_segments_from_contacts(segments, known)

    diarize_meta: dict[str, Any] | None = None
    if args.diarize:
        audio_root = Path(args.audio_root).resolve()
        audio_path = resolve_audio_path(
            video, audio_root=audio_root, explicit=explicit_audio
        )
        if audio_path is None or not audio_path.is_file():
            logger.error(
                "Skipping {} — no audio (download Opus first or pass --audio-path)",
                video_id,
            )
            return None
        logger.info("Diarizing {}", audio_path)
        with gpu_run(
            "whisperx_diarization",
            device=args.device,
            video_id=video_id,
            jurisdiction_id=jurisdiction_id,
        ):
            diarize_meta = diarize_audio_whisperx(
                audio_path,
                model_size=args.whisper_model,
                device=args.device,
                known_names=[k.get("person_name", "") for k in known],
            )
        segments = merge_caption_speakers(segments, diarize_meta["segments"])
        source_parts.append(f"whisperx_diarization ({audio_path.name})")
    elif any(s.get("speaker") for s in segments):
        pass
    else:
        for seg in segments:
            seg.setdefault("speaker", None)
            if not seg.get("speaker_guess"):
                seg.setdefault("speaker_guess", None)

    source_note = "; ".join(source_parts)
    agenda_blocks = segment_agenda_blocks(segments, known)
    agenda_hints = format_agenda_presenter_hints_block(
        agenda_blocks,
        jurisdiction_id=jurisdiction_id,
    )
    from llm.gemini.legislation_analysis import (
        format_pre_gemini_agenda_legislation_hints,
    )

    agenda_leg_hints = format_pre_gemini_agenda_legislation_hints(
        agenda_blocks, jurisdiction_id=jurisdiction_id
    )
    if agenda_blocks:
        logger.info("Built {} agenda segment hint(s) for presenter linking", len(agenda_blocks))

    # Scraped official record (agenda/minutes PDF text) as supporting context,
    # matched by jurisdiction geoid + meeting date. Opt out with
    # --no-document-context. Best-effort: absence yields '' (no fabrication).
    document_text = ""
    if getattr(args, "use_document_context", True):
        from llm.gemini.transcript_db import fetch_meeting_document_text

        geoid = jurisdiction_id.rsplit("_", 1)[-1] if jurisdiction_id else ""
        if geoid.isdigit():
            try:
                document_text = fetch_meeting_document_text(
                    _database_url(getattr(args, "database_url", None) or None),
                    census_geoid=geoid,
                    event_date=video.event_date,
                )
            except Exception as exc:  # noqa: BLE001 — context must not abort the run
                logger.warning("Document-context lookup failed for {}: {}", video_id, exc)

    transcript_block = build_transcript_block(
        speaker_hints=speaker_hints,
        segments=segments,
        source_note=source_note,
        agenda_hints=agenda_hints,
        agenda_legislation_hints=agenda_leg_hints,
        document_text=document_text,
    )

    transcript_meta: dict[str, Any] = {
        "video_id": video_id,
        "video_url": video.video_url,
        "title": video.title,
        "event_date": video.event_date,
        "jurisdiction_id": jurisdiction_id,
        "youtube": yt,
        # Where the transcript text came from (shown in the "how this summary was made" panel, #798).
        "source": source_note,
        "diarize": diarize_meta,
        "segment_count": len(segments),
        "transcript_chars": len(transcript_block),
        "formatted_preview": transcript_block[:2000],
    }

    prompt_path = Path(args.prompt_file).resolve()
    user_message = ""
    if build_message:
        user_message = build_cacheable_part1_message(
            prompt_path.read_text(encoding="utf-8").strip(),
            transcript_block,
            video,
            task_line=PART1_TASK_LINE,
        )
    return Part1Request(
        video=video,
        model=(args.model or default_flash_lite_model()).strip(),
        user_message=user_message,
        prompt_path=prompt_path,
        transcript_block=transcript_block,
        transcript_meta=transcript_meta,
        agenda_blocks=agenda_blocks,
        state_code=state_code,
        out_dir=out_dir,
    )


def save_part1_response(
    request: Part1Request,
    response_text: str,
    args: argparse.Namespace,
    *,
    usage: dict[str, Any] | None = None,
    generation_source: str = "ai_studio_api",
    pipeline: str = "transcript_flash_lite",
    extra_meta: dict[str, Any] | None = None,
) -> Path:
    """Write one Part 1 response (analysis JSON, meta, bronze stamps) and return
    the analysis path. The same path whichever way the response was produced."""
    request.transcript_meta["formatted_transcript"] = request.transcript_block
    return save_transcript_policy_output(
        request.out_dir,
        request.video,
        model=request.model,
        response_text=response_text,
        prompt_path=request.prompt_path,
        transcript_meta=request.transcript_meta,
        geocode_places=getattr(args, "geocode_places", False),
        agenda_blocks=request.agenda_blocks,
        enrich_legislation=not getattr(args, "skip_legislation_enrich", False),
        persist_bronze=getattr(args, "persist_bronze", False),
        database_url=_database_url(getattr(args, "database_url", None) or None),
        state_code=request.state_code,
        record_db_events=_db_events_enabled(args),
        defer_report_event=getattr(args, "run_part_2", False),
        usage=usage,
        generation_source=generation_source,
        pipeline=pipeline,
        extra_meta=extra_meta,
        analysis_tier=_analysis_tier(args),
    )


def _call_part1_text(request: Part1Request, args: argparse.Namespace, api_key: str, user_text: str) -> Any:
    return call_gemini_text(
        api_key=api_key,
        model=request.model,
        user_text=user_text,
        system_instruction=args.system_instruction,
        temperature=args.temperature,
        max_output_tokens=args.max_output_tokens,
        thinking_budget=_thinking_budget_arg(args),
        thinking_level=_thinking_level_arg(args),
        json_mode=not getattr(args, "no_json_mode", False),
    )


def _usage_dict(result: Any) -> dict[str, Any] | None:
    usage = getattr(result, "usage", None)
    return usage.as_dict() if usage is not None else None


def _sum_usage(rows: list[dict[str, Any] | None]) -> dict[str, Any] | None:
    """Add up the token counts and latency of several calls; ``None`` when none was captured."""
    present = [r for r in rows if r]
    if not present:
        return None
    out: dict[str, Any] = {}
    for row in present:
        for key, val in row.items():
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                out[key] = (out.get(key) or 0) + val
            else:
                out.setdefault(key, val)
    return out


def call_part1_maybe_chunked(
    request: Part1Request, args: argparse.Namespace, api_key: str
) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
    """Part 1 for one video: ``(response_text, usage, extra_meta)``.

    One call when the prompt fits. When the provider refuses it as over the long-prompt price tier
    (``ClaudePromptTooLongError``), or ``--chunk-prompt-tokens`` says it is too long up front, the
    transcript is sent in consecutive parts and the answers are merged (#1574).
    Metadata identifies chunked responses and answers that hit the provider's output cap.
    When a part fails, its raw reply lets the save step record the failure and retain the reply.
    """
    from llm.gemini.part1_chunking import (
        chunks_needed,
        estimate_tokens,
        transcript_body,
    )

    message = request.user_message
    body_chars = len(transcript_body(request.transcript_block)[1])
    budget = int(getattr(args, "chunk_prompt_tokens", 0) or 0)
    parts = 0
    if budget > 0 and estimate_tokens(message) > budget:
        parts = chunks_needed(
            prompt_tokens=estimate_tokens(message), limit=budget, prompt_chars=len(message), body_chars=body_chars
        )
        logger.info("{}: prompt ~{:,} tokens over --chunk-prompt-tokens {:,}; {} parts",
                    request.video.video_id, estimate_tokens(message), budget, parts)  # fmt: skip
    if parts == 0:
        try:
            result = _call_part1_text(request, args, api_key, message)
            return result.text, _usage_dict(result), None
        except ClaudeTruncatedError as exc:
            return exc.text, _usage_dict(exc), {"provider_truncated": True}
        except ClaudePromptTooLongError as exc:
            parts = chunks_needed(
                prompt_tokens=exc.tokens, limit=exc.limit, prompt_chars=len(message), body_chars=body_chars
            )
            logger.warning("{}: {}; splitting the transcript into {} parts", request.video.video_id, exc, parts)
    return _run_part1_chunks(request, args, api_key, parts)


def _run_part1_chunks(
    request: Part1Request, args: argparse.Namespace, api_key: str, parts: int
) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
    from collections import deque

    from llm.gemini.part1_chunking import merge_part1_analyses, split_transcript_block

    prompt_text = request.prompt_path.read_text(encoding="utf-8").strip()
    pending = deque((block, 0) for block in split_transcript_block(request.transcript_block, parts))
    roots: list[dict[str, Any]] = []
    usages: list[dict[str, Any] | None] = []
    while pending:
        block, depth = pending.popleft()
        part = len(roots) + 1
        total = part + len(pending)
        message = build_cacheable_part1_message(prompt_text, block, request.video, task_line=PART1_TASK_LINE)
        logger.info("{}: Part 1 transcript part {}/{}", request.video.video_id, part, total)
        try:
            result = _call_part1_text(request, args, api_key, message)
        except ClaudePromptTooLongError:
            children = split_transcript_block(block, 2)
            if depth >= 2 or len(children) <= 1:
                raise
            pending.extendleft((child, depth + 1) for child in reversed(children))
            continue
        except ClaudeTruncatedError as exc:
            usages.append(_usage_dict(exc))
            return exc.text, _sum_usage(usages), {
                "chunked": {"chunks": total, "failed_part": part},
                "provider_truncated": True,
            }
        usages.append(_usage_dict(result))
        reply = parse_model_json(result.text)
        root = coerce_part1_root(reply.obj)
        outcome = classify_part1(root, response_text=result.text, truncated=reply.truncated)
        if not outcome.analyzed or root is None:
            return result.text, _sum_usage(usages), {"chunked": {"chunks": total, "failed_part": part}}
        # Nullable item lists mean no items in this part. A null would otherwise
        # be merged as a scalar and prevent later item lists from being combined.
        roots.append({
            **root,
            "decisions": root.get("decisions") or [],
            "uncontested_items": root.get("uncontested_items") or [],
        })
    merged = merge_part1_analyses(roots)
    return json.dumps(merged, ensure_ascii=False), _sum_usage(usages), {"chunked": {"chunks": len(roots)}}


# Usage rows for Part 1 carry stage "part1", so LLM_BUDGET_USD_PART1 is this step's own daily limit (#3031).
BUDGET_STAGE = "part1"


def budget_stop_reason(args: argparse.Namespace, *, check: Any = None) -> str | None:
    """Why the next meeting's Part 1 call must not go out, or None when it fits the spending budget (#3031).

    Asked before every meeting, so a run that reaches the day's or month's limit stops at the next meeting rather than
    at the next jurisdiction. Spend is read from the usage logs, which each call appends as it finishes, so this run's
    own calls count. No check when nothing is sent (``--transcript-only``). Gemini is left to its key pool, which picks
    a free or paid key per call (``genai_text_client``); the analyze launcher's per-jurisdiction check still holds it.
    """
    if getattr(args, "transcript_only", False):
        return None
    model = (getattr(args, "model", None) or default_flash_lite_model()).strip()
    if model.lower().startswith("gemini"):
        return None
    if check is None:
        from llm.usage.budget import check_budget as check
    decision = check(model=model, stage=BUDGET_STAGE)
    return None if decision.allowed else decision.reason


def process_one_video(
    video: VideoRow,
    args: argparse.Namespace,
    *,
    speaker_hints: str,
    known: list[dict[str, str]],
    api_key: str,
) -> Path | None:
    """Fetch transcript (and optional policy JSON) for one video. Returns analysis path if any.

    #451: one MLflow trace per meeting (``llm.tracing``), with spans for the transcript load, the model call and the
    save; its id goes into the meta file as ``mlflow_trace_id``. A no-op when tracing is off.
    """
    jev_gate = (
        getattr(args, "skip_jev_below", None) is not None or getattr(args, "skip_jev_meeting_below", None) is not None
    )
    with meeting_trace(
        video.video_id.strip(),
        stage="part1",
        jurisdiction_id=video.jurisdiction_id,
        transcript_only=bool(args.transcript_only),
        jev_gate=jev_gate,
        # The Jev screen runs before a video is picked: a video it skips never reaches here, so a traced video with
        # the gate on was kept by it. With the gate off the screen wasn't used.
        jev_decision="kept" if jev_gate else "not_screened",
    ) as trace:
        return _process_one_video_traced(
            video, args, speaker_hints=speaker_hints, known=known, api_key=api_key, trace=trace
        )


def _process_one_video_traced(
    video: VideoRow,
    args: argparse.Namespace,
    *,
    speaker_hints: str,
    known: list[dict[str, str]],
    api_key: str,
    trace: Any,
) -> Path | None:
    with trace_span("transcript_load", span_type="RETRIEVER") as load_span:
        request = prepare_part1_request(
            video,
            args,
            speaker_hints=speaker_hints,
            known=known,
            build_message=not args.transcript_only,
        )
        load_span.set(found=request is not None)
        if request is not None:
            load_span.set_text("transcript", getattr(request, "transcript_block", None))
            load_span.set(
                agenda_blocks=len(getattr(request, "agenda_blocks", None) or []),
                state_code=getattr(request, "state_code", None),
                caption_source=(getattr(request, "transcript_meta", None) or {}).get("source"),
            )
    if request is None:
        trace.set(outcome="no_transcript")
        return None
    video = request.video
    video_id = video.video_id.strip()
    jurisdiction_id = video.jurisdiction_id
    state_code = request.state_code
    transcript_block = request.transcript_block
    transcript_meta = request.transcript_meta
    model = request.model

    if args.transcript_only:
        out_dir = Path(args.output_dir).resolve()
        path = transcript_cache_path(
            out_dir,
            jurisdiction_id,
            title=video.title or "",
            event_date=video.event_date,
            state_code=state_code,
            channel_id=getattr(video, "channel_id", None),
            video_id=video_id,
        )
        transcript_meta["formatted_transcript"] = transcript_block
        path.write_text(json.dumps(transcript_meta, indent=2) + "\n", encoding="utf-8")
        logger.info("Wrote transcript {}", path)
        trace.set(outcome="transcript_only")
        return path

    logger.info("Calling {} ({})", model, "AI Studio API")
    prompt_path = getattr(request, "prompt_path", None)
    prompt_sha = prompt_file_sha256(prompt_path) if prompt_path else None
    with trace_span(
        "llm_call",
        span_type="LLM",
        model=model,
        prompt_file=prompt_path.name if prompt_path else None,
        prompt_sha256=prompt_sha,
    ) as call_span:
        call_span.set_text("user_message", getattr(request, "user_message", None))
        with llm_call_context(stage="part1", video_id=video_id, jurisdiction_id=jurisdiction_id):
            response_text, usage, chunk_meta = call_part1_maybe_chunked(request, args, api_key)
        call_span.set(usage=usage, chunked=bool(chunk_meta))
        call_span.set_text("response", response_text)

    save_kwargs: dict[str, Any] = {"usage": usage}
    extra_meta = with_trace_id(chunk_meta, trace.trace_id)
    if extra_meta:
        save_kwargs["extra_meta"] = extra_meta
    with trace_span("parse_and_save", span_type="PARSER") as save_span:
        analysis_path = save_part1_response(request, response_text, args, **save_kwargs)
        save_span.set(saved=analysis_path is not None)
    trace.set(outcome="analyzed", model=model, prompt_sha256=prompt_sha)
    if args.run_part_2 and analysis_path is not None:
        try:
            raw_analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            raw_analysis = {}
        if analysis_ready_for_part2(raw_analysis):
            analysis = coalesce_part1_analysis(raw_analysis)
            if analysis.get("_error") or not _part1_json_ok(analysis):
                logger.warning(
                    "Part 1 sparse for {} (continuing Part 2): {}",
                    video_id,
                    str(analysis.get("_error") or "no decisions[]")[:240],
                )
            try:
                report_path = write_part2_report(
                    analysis_path,
                    generate_part2_markdown(
                        analysis, args, api_key, analysis_path=analysis_path
                    ),
                    validate_mermaid=not getattr(args, "no_validate_mermaid", False),
                )
                if _db_events_enabled(args):
                    _record_policy_event_safe(
                        video_id,
                        stage="report",
                        ok=True,
                        path=report_path,
                        tier=_analysis_tier(args),
                    )
            except Exception as exc:
                if _db_events_enabled(args):
                    _record_policy_event_safe(
                        video_id,
                        stage="report",
                        ok=False,
                        error=str(exc),
                        tier=_analysis_tier(args),
                    )
                raise
        else:
            # No report stamp: the analysis stamp already holds this failure, and a report
            # that was never attempted is not a report error (#1570).
            logger.error(
                "Skipping Part 2 for {} — Part 1 JSON invalid (re-run Part 1 or check 02_analysis/)",
                video_id,
            )
    return analysis_path


def select_bronze_videos(
    args: argparse.Namespace, jurisdiction_id: str, *, newest_n: int = 0
) -> list[VideoRow]:
    """The jurisdiction's bronze videos for this run, after the ``--shard`` slice."""
    db_url = _database_url(args.database_url or None)
    videos = fetch_videos(
        db_url,
        jurisdiction_id,
        limit=args.limit,
        video_id=(args.video_id or "").strip() or None,
        order_by=args.order_by,
        only_has_transcript=getattr(args, "only_has_transcript", False),
        dedupe_duplicate_meetings=not newest_n,
        include_localview=getattr(args, "include_localview", False),
        # Untyped videos with a meeting title (#627): opt-in, and on for --newest.
        include_untyped_meetings=bool(getattr(args, "include_untyped_meetings", False) or newest_n),
        days=getattr(args, "days", None),
    )
    if not videos:
        hint = ""
        if getattr(args, "only_has_transcript", False):
            hint = (
                " (no rows with bronze_event_youtube_transcript.has_transcript — "
                "run packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py first)"
            )
        raise SystemExit(f"No bronze videos for {jurisdiction_id}{hint}")

    from llm.gemini.analyze_backlog import _stable_shard_bucket, parse_shard

    shard = parse_shard(getattr(args, "shard", "") or None)
    if shard is not None:
        shard_index, shard_count = shard
        total = len(videos)
        videos = [
            v
            for v in videos
            if _stable_shard_bucket(v.video_id, shard_count) == shard_index
        ]
        logger.info(
            "Shard {}/{}: processing {} of {} videos for {}",
            shard_index,
            shard_count,
            len(videos),
            total,
            jurisdiction_id,
        )
    return videos


def iter_videos_to_analyze(
    videos: list[VideoRow],
    args: argparse.Namespace,
    jurisdiction_id: str,
    state_code: str | None,
) -> Iterator[VideoRow]:
    """Yield the videos that still need Part 1: not excluded as a non-meeting, not
    already analyzed (``--skip-analyzed``), with the bronze transcript synced to the
    local cache first when asked. Shared by the interactive loop and the Batch API
    runner (#264), so both work the same list."""
    db_url = _database_url(args.database_url or None)
    from scrapers.youtube.backfill_jurisdiction_transcripts import (
        fetch_video_row,
        write_local_from_bronze,
    )

    out_dir = Path(args.output_dir).resolve()
    from llm.gemini.policy_exclusions import is_policy_video_excluded

    for i, video in enumerate(videos, 1):
        if is_policy_video_excluded(
            out_dir,
            jurisdiction_id,
            video.video_id,
            state_code=state_code,
            channel_id=getattr(video, "channel_id", None),
        ):
            logger.info(
                "[{}/{}] Skip {} — excluded non-meeting (05_exceptions/)",
                i,
                len(videos),
                video.video_id,
            )
            continue
        jev_skip = getattr(args, "_jev_skip_video_ids", None) or set()
        if video.video_id in jev_skip:
            logger.info(
                "[{}/{}] Skip {} — Jev screen below keep threshold "
                "(--skip-jev-meeting-below / --skip-jev-below)",
                i,
                len(videos),
                video.video_id,
            )
            continue
        if getattr(args, "skip_analyzed", False):
            existing = resolve_analysis_path(
                out_dir,
                jurisdiction_id,
                video_id=video.video_id,
                title=video.title or "",
                event_date=video.event_date,
                state_code=state_code,
                channel_id=getattr(video, "channel_id", None),
            )
            tier = _analysis_tier(args)
            if existing is not None:
                existing = _with_tier_suffix(existing, tier)
            if existing is not None and existing.is_file() and not _analysis_file_usable(existing):
                # Empty or truncated (an interrupted run): not an analysis, so redo it (#825).
                logger.warning(
                    "[{}/{}] {} — {} analysis file is empty or not JSON ({}); analysing again",
                    i,
                    len(videos),
                    video.video_id,
                    tier,
                    existing.name,
                )
            elif existing is not None and existing.is_file():
                logger.info(
                    "[{}/{}] Skip {} — {} analysis exists ({})",
                    i,
                    len(videos),
                    video.video_id,
                    tier,
                    existing.name,
                )
                continue
            allow = getattr(args, "_full_eligible_video_ids", None)
            if tier == "full" and allow is not None and video.video_id not in allow:
                logger.info(
                    "[{}/{}] Skip {} — not eligible for full (filters / need light first)",
                    i,
                    len(videos),
                    video.video_id,
                )
                continue

        if getattr(args, "ensure_local_from_bronze", False):
            from llm.gemini.transcript_cache_paths import load_local_transcript_payload

            if load_local_transcript_payload(
                out_dir,
                jurisdiction_id,
                video_id=video.video_id,
                title=video.title or "",
                event_date=video.event_date,
                state_code=state_code,
                channel_id=getattr(video, "channel_id", None),
            ) is None:
                row = fetch_video_row(db_url, jurisdiction_id, video.video_id)
                if row and write_local_from_bronze(
                    db_url, out_dir, jurisdiction_id, row, state_code=state_code
                ):
                    logger.info("Synced bronze transcript to local cache for {}", video.video_id)
                else:
                    logger.warning(
                        "No local cache for {} (bronze sync missed); process will try YouTube captions",
                        video.video_id,
                    )

        logger.info(
            "[{}/{}] {} — {}",
            i,
            len(videos),
            video.video_id,
            (video.title or "")[:80],
        )
        yield video


def run_pipeline(args: argparse.Namespace) -> None:
    load_dotenv(_REPO_ROOT / ".env")
    newest_n = int(getattr(args, "newest", 0) or 0)
    tier = _analysis_tier(args)
    if newest_n > 0:
        args.from_bronze = True
        args.limit = newest_n
        args.order_by = "published_at"
        args.use_local_transcript = True
        # Split light/full: --newest no longer implies Part 2; shell launches
        # reports-* with --part-2-only. Opt in with --run-part-2 (#755).
        if not getattr(args, "run_part_2", False) and not getattr(args, "part_2_only", False):
            args.run_part_2 = False
        args.only_has_transcript = True
        args.ensure_local_from_bronze = True
        args.skip_analyzed = True

    # Default prompts by tier when the caller left the built-in Part 1 path.
    prompt_file = Path(getattr(args, "prompt_file", None) or DEFAULT_PROMPT_PART_1)
    if prompt_file.resolve() == Path(DEFAULT_PROMPT_PART_1).resolve():
        if tier == "light":
            lite = _REPO_ROOT / "prompts" / "policy_analysis_lite.md"
            if lite.is_file():
                args.prompt_file = lite
        else:
            args.prompt_file = DEFAULT_PROMPT_PART_1

    # --from-bronze is transcript-driven by default: only analyze rows bronze knows
    # have a transcript. Without this, the batch pulls every video on the channel
    # (PSAs, promos, …) and each captionless one errors on the live YouTube fallback.
    # Opt out with --include-no-transcript.
    if args.from_bronze and not getattr(args, "include_no_transcript", False):
        args.only_has_transcript = True

    # Prefer disk captions when batching from bronze; sync bronze → 01_transcripts/ first.
    if args.from_bronze and args.use_local_transcript:
        args.ensure_local_from_bronze = True

    from llm.gemini.tier_model_guard import tier_model_conflict

    _conflict = tier_model_conflict(
        tier=_analysis_tier(args),
        model=(args.model or "").strip(),
        part_2_model=(args.part_2_model or "").strip(),
        gemini_default=default_flash_lite_model(),
    )
    if _conflict:
        raise SystemExit(_conflict)

    # A dry run never calls a model, so it skips the key check too (the Gemini probe is a real call,
    # #2688), in every mode including --part-2-only (#3021).
    needs_api = not args.transcript_only and not args.dry_run
    api_key = ""
    if needs_api and uses_no_gemini_key(args.model, args.part_2_model):
        # DeepSeek and Anthropic keys are resolved inside call_gemini_text; probing a Gemini key
        # here would fail on Gemini billing (402) for a run that never calls Gemini.
        api_key = "no-gemini-key"
    elif needs_api:
        api_key = ensure_valid_gemini_api_key(
            env_path=_REPO_ROOT / ".env",
            model=(args.model or args.part_2_model or default_flash_lite_model()).strip(),
        )
    if args.transcript_only and args.run_part_2:
        raise SystemExit("--transcript-only cannot be combined with --run-part-2")

    from llm.gemini.transcript_cache_paths import resolve_canonical_jurisdiction_id

    jurisdiction_id = resolve_canonical_jurisdiction_id(
        (args.jurisdiction_id or DEFAULT_JURISDICTION_ID).strip()
    )
    state_code = _policy_state_code(args)

    if args.part_2_only:
        run_part2_only_batch(args, api_key)
        return

    speaker_hints, known = load_speaker_context(args, jurisdiction_id)

    # Jev gates (#704): load once per run; unscreened ids are never in these sets.
    jev_skip: set[str] = set()
    db_url_for_jev = _database_url(args.database_url or None)
    if getattr(args, "skip_jev_below", None) is not None and db_url_for_jev:
        from llm.typesafe.screen_transcripts import jev_skip_video_ids

        decision_skip = jev_skip_video_ids(db_url_for_jev, float(args.skip_jev_below))
        logger.info(
            "Jev decisions gate --skip-jev-below {}: {:,} video(s) to skip",
            args.skip_jev_below,
            len(decision_skip),
        )
        jev_skip |= decision_skip
    if getattr(args, "skip_jev_meeting_below", None) is not None and db_url_for_jev:
        from llm.typesafe.screen_transcripts import jev_skip_meeting_video_ids

        meeting_skip = jev_skip_meeting_video_ids(
            db_url_for_jev, float(args.skip_jev_meeting_below)
        )
        logger.info(
            "Jev meeting-kind gate --skip-jev-meeting-below {}: {:,} video(s) to skip",
            args.skip_jev_meeting_below,
            len(meeting_skip),
        )
        jev_skip |= meeting_skip
    args._jev_skip_video_ids = jev_skip

    # Full-tier eligibility (#755): require light stamp + OR of --full-filters.
    args._full_eligible_video_ids = None
    if tier == "full" and db_url_for_jev:
        from llm.gemini.full_analysis_filters import (
            eligible_full_video_ids,
            normalize_full_filters,
        )

        raw_filters = getattr(args, "full_filters", None) or []
        if isinstance(raw_filters, str):
            raw_filters = [p.strip() for p in raw_filters.split(",") if p.strip()]
        filters = normalize_full_filters(raw_filters)
        if not filters:
            raise SystemExit(
                "Full analysis requires --full-filters (e.g. has_decisions,interestingness)"
            )
        # Candidate pool = this jurisdiction's bronze videos (filtered after fetch).
        preview = select_bronze_videos(args, jurisdiction_id, newest_n=newest_n)
        args._full_eligible_video_ids = eligible_full_video_ids(
            db_url_for_jev,
            [v.video_id for v in preview],
            filters,
            require_light=True,
            require_full_analysis=False,
        )
        logger.info(
            "Full filters {}: {:,} eligible of {:,} candidate video(s)",
            ",".join(filters),
            len(args._full_eligible_video_ids),
            len(preview),
        )

    if args.from_bronze:
        videos = select_bronze_videos(args, jurisdiction_id, newest_n=newest_n)
        if args.dry_run:
            for i, v in enumerate(videos, 1):
                ed = v.event_date or "?"
                lu = v.last_updated.isoformat() if v.last_updated else "?"
                print(
                    f"{i:3}. {v.video_id}  event_date={ed}  last_updated={lu}  {v.title or ''}"
                )
            return

        for video in iter_videos_to_analyze(videos, args, jurisdiction_id, state_code):
            stop = budget_stop_reason(args)
            if stop:
                # The launcher reads this line; the run ends cleanly (exit 0) with the meetings done so far.
                logger.warning("STOP: budget: {} (before {})", stop, video.video_id)
                return
            try:
                process_one_video(
                    video, args, speaker_hints=speaker_hints, known=known, api_key=api_key
                )
            except GenAITransientGiveUp as exc:
                # Google-side network flake — never fatal, even with --stop-on-error.
                logger.warning("Skip {} — transient infra give-up: {}", video.video_id, exc)
                if _db_events_enabled(args):
                    _record_policy_event_safe(
                        video.video_id, stage="analysis", ok=False, error=str(exc)
                    )
                continue
            except ClaudePromptTooLongError as exc:
                # Not sent: the transcript is over the long-prompt price tier (#871). Never fatal.
                logger.warning("Skip {} — {}", video.video_id, exc)
                if _db_events_enabled(args):
                    _record_policy_event_safe(
                        video.video_id, stage="analysis", ok=False, error=str(exc)
                    )
                continue
            except Exception as exc:
                # Opt-in: a pool-wide daily-quota wall, a sustained server-overload give-up,
                # OR a retired/unavailable-model give-up propagates so a model-cycling
                # driver can rotate models / wait (Pacific reset for quota, short cooldown
                # for overload, permanent drop for a retired model). Default-off, so
                # existing callers see the unchanged log-and-continue behaviour.
                if getattr(args, "stop_on_quota", False) and isinstance(
                    exc,
                    (
                        GenAIDailyQuotaGiveUp,
                        GenAIServerOverloadGiveUp,
                        GenAIModelUnavailableGiveUp,
                    ),
                ):
                    if isinstance(exc, GenAIDailyQuotaGiveUp):
                        wall = "daily quota wall"
                    elif isinstance(exc, GenAIModelUnavailableGiveUp):
                        wall = "model unavailable (retired)"
                    else:
                        wall = "server overload"
                    logger.warning(
                        "Stopping batch for {} — {} (stop_on_quota): {}",
                        jurisdiction_id,
                        wall,
                        exc,
                    )
                    raise
                logger.exception("Failed {}: {}", video.video_id, exc)
                if _db_events_enabled(args):
                    _record_policy_event_safe(
                        video.video_id, stage="analysis", ok=False, error=str(exc)
                    )
                if args.stop_on_error:
                    raise
        return

    video_id = (args.video_id or "").strip()
    if not video_id:
        raise SystemExit("Pass --video-id or use --from-bronze")

    video = single_video_row(args, jurisdiction_id, video_id)
    if args.dry_run:
        planned = _planned_analysis_path(args, video, state_code, tier)
        print(
            f"Dry run: would analyze {video.video_id}  event_date={video.event_date or '?'}  "
            f"title={video.title or '?'}  model={(args.model or default_flash_lite_model()).strip()}"
        )
        print(f"  analysis file: {planned}")
        return

    stop = budget_stop_reason(args)
    if stop:
        logger.warning("STOP: budget: {} (before {})", stop, video.video_id)
        return
    process_one_video(
        video, args, speaker_hints=speaker_hints, known=known, api_key=api_key
    )


def single_video_row(args: argparse.Namespace, jurisdiction_id: str, video_id: str) -> VideoRow:
    """The ``--video-id`` row: ``--title`` / ``--event-date`` when given, else the bronze row's (#2688).

    Without a title and date the analysis is saved as ``unknown-date_untitled.json``, which later steps
    can't place. A failed lookup (no database, no row) keeps the flags and logs a warning.
    """
    video = VideoRow(
        video_id=video_id,
        video_url=f"https://www.youtube.com/watch?v={video_id}",
        title=args.title,
        last_updated=None,
        event_date=args.event_date,
        audio_file_path=None,
        jurisdiction_id=jurisdiction_id,
    )
    if args.title and args.event_date:
        return video
    try:
        rows = fetch_videos(
            _database_url(args.database_url or None), jurisdiction_id, video_id=video_id, limit=1
        )
    except Exception as exc:  # noqa: BLE001 - a missing lookup must not stop a single-video run
        logger.warning("No bronze row lookup for {} ({}); using --title / --event-date", video_id, exc)
        return video
    if not rows:
        logger.warning("No bronze row for {} in {}; using --title / --event-date", video_id, jurisdiction_id)
        return video
    row = rows[0]
    return replace(
        row,
        title=args.title or row.title,
        event_date=args.event_date or row.event_date,
        jurisdiction_id=jurisdiction_id,
    )


def _planned_analysis_path(
    args: argparse.Namespace, video: VideoRow, state_code: str | None, tier: str
) -> Path:
    """Where ``save_transcript_policy_output`` would write the analysis, without creating any folder."""
    from llm.gemini.transcript_cache_paths import analysis_dir, media_filename

    folder = analysis_dir(
        Path(args.output_dir).resolve(),
        video.jurisdiction_id,
        state_code=state_code,
        channel_id=video.channel_id,
        video_id=video.video_id,
    )
    return _with_tier_suffix(folder / media_filename(video.title or "", video.event_date, suffix=".json"), tier)


def build_parser() -> argparse.ArgumentParser:
    """Argument parser for the analyze pipeline.

    Factored out of ``main`` so in-process drivers (e.g. ``llm.gemini.analyze_backlog``)
    can derive a complete defaults-populated ``Namespace`` via ``parse_args([])`` instead
    of hand-maintaining the full attribute set ``run_pipeline`` expects.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", default="", help="YouTube video id (single-video mode)")
    parser.add_argument(
        "--from-bronze",
        action="store_true",
        help="Process videos from bronze.bronze_event_youtube",
    )
    parser.add_argument(
        "--order-by",
        choices=("meeting_date", "last_updated", "published_at"),
        default="meeting_date",
        help="Batch sort: published_at / meeting_date = newest first; last_updated = catalog touch time",
    )
    parser.add_argument(
        "--newest",
        type=int,
        default=0,
        metavar="N",
        help="Analyze N newest meetings with bronze captions (sets --from-bronze, local cache, Part 1+2)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        metavar="D",
        help="Only videos uploaded (or held) in the last D days; --newest / --limit still cap the count (#2988)",
    )
    parser.add_argument(
        "--only-has-transcript",
        action="store_true",
        help="(default with --from-bronze) only rows where bronze.has_transcript is true",
    )
    parser.add_argument(
        "--include-localview",
        action="store_true",
        help="Also analyze LocalView videos (datasource='localview'); off by default (#1660)",
    )
    parser.add_argument(
        "--include-untyped-meetings",
        action="store_true",
        help="Also analyze videos typed OTHER/UNKNOWN whose title names a meeting (meeting, council, commission, "
        "committee, board, hearing, briefing); on by default with --newest (#627)",
    )
    parser.add_argument(
        "--include-no-transcript",
        action="store_true",
        help="Opt out of the transcript-only default: also process bronze rows with "
        "no transcript (will try a live YouTube caption fetch — noisy for PSAs/promos)",
    )
    parser.add_argument(
        "--ensure-local-from-bronze",
        action="store_true",
        help="Copy bronze transcript JSON to local cache before analysis if missing",
    )
    parser.add_argument(
        "--skip-analyzed",
        action="store_true",
        help="Skip videos that already have 02_analysis/*_analysis.json",
    )
    parser.add_argument(
        "--skip-jev-below",
        type=float,
        default=None,
        metavar="P",
        help="Skip videos whose Jev has_decisions_p is below P (unscreened never skipped)",
    )
    parser.add_argument(
        "--skip-jev-meeting-below",
        type=float,
        default=None,
        metavar="T",
        help="Skip videos whose Jev keep-score P(government_meeting)+P(town_hall) "
        "is below T (default for data_centers launches: 0.6; unscreened never skipped)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="With --from-bronze: max videos (default: all rows for jurisdiction)",
    )
    parser.add_argument(
        "--shard",
        default="",
        help="Partition this jurisdiction's videos into n disjoint shards and process only "
        "shard i (0-based) via a stable MD5(video_id) hash, e.g. --shard 0/3. Run n processes "
        "(--shard 0/3, 1/3, …) for intra-jurisdiction parallelism with no overlap.",
    )
    parser.add_argument(
        "--database-url",
        default="",
        help="Postgres URL (default NEON_DATABASE_URL_DEV / NEON_DATABASE_URL)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List what would run (with --from-bronze: the videos; with --video-id: the video and "
        "its planned analysis file; with --part-2-only: the analyses it would report on and their "
        "report files). No model call, no file written (#2688, #3021).",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="With --from-bronze: stop batch on first failure (default: continue)",
    )
    parser.add_argument(
        "--jurisdiction-id",
        default=DEFAULT_JURISDICTION_ID,
        help="e.g. municipality_0177256 (required for a real run; no Tuscaloosa demo default, #593)",
    )
    parser.add_argument(
        "--state",
        default="",
        help="Two-letter state for policy cache and scraped_meetings paths (e.g. GA)",
    )
    parser.add_argument(
        "--scraped-cache-dir",
        default="",
        help="Override path to municipality scrape cache (contacts.json)",
    )
    parser.add_argument("--title", default=None, help="Meeting title for metadata")
    parser.add_argument("--event-date", default=None, help="Meeting date label")
    parser.add_argument(
        "--prompt-file",
        type=Path,
        default=DEFAULT_PROMPT_PART_1,
        help="Policy prompt with <transcript> placeholder",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
    )
    parser.add_argument(
        "--model",
        default="",
        help="Default: GEMINI_FLASH_LITE_MODEL or gemini-2.5-flash-lite (~3x faster; 330s wall-clock guards hangs); a deepseek-* model (e.g. deepseek-flash) routes to DeepSeek instead of Gemini",
    )
    parser.add_argument("--system-instruction", default="", help="Optional system prompt")
    parser.add_argument("--temperature", type=float, default=0.1)
    parser.add_argument("--max-output-tokens", type=int, default=65536)
    parser.add_argument(
        "--chunk-prompt-tokens",
        type=int,
        default=int(os.getenv("PART1_CHUNK_PROMPT_TOKENS", "0") or 0),
        help="Split the transcript into parts when the Part 1 prompt is estimated over this many tokens, "
        "and merge the answers (#1574). 0 (default) splits only when the provider refuses the prompt as "
        "over its long-prompt price tier. Use about 60000 to re-run answers that were cut off.",
    )
    parser.add_argument(
        "--thinking-budget",
        type=int,
        default=int(os.getenv("GEMINI_THINKING_BUDGET", "0")),
        help="Thinking-token cap for gemini-2.5-flash* (billed as output). 0 = off "
        "(default, env GEMINI_THINKING_BUDGET); -1 = the model's own default",
    )
    parser.add_argument(
        "--thinking-level",
        choices=("lowest", "minimal", "low", "medium", "high", "xhigh", "default"),
        default=os.getenv("GEMINI_THINKING_LEVEL", "lowest"),
        help="Thinking level for the Gemini 3.x/4 models, which take a level, not a budget. "
        "lowest = each model's lowest (default, env GEMINI_THINKING_LEVEL); default = the model's own",
    )
    parser.add_argument(
        "--no-json-mode",
        action="store_true",
        help="Do not ask for application/json output on Part 1 (free text, as before #263)",
    )
    parser.add_argument(
        "--transcript-languages",
        nargs="+",
        default=["en"],
        help="Preferred YouTube caption languages",
    )
    parser.add_argument(
        "--transcript-only",
        action="store_true",
        help="Fetch/format transcript only; no API call",
    )
    parser.add_argument(
        "--use-local-transcript",
        action="store_true",
        help="Prefer existing gemini_transcript_policy JSON; with --from-bronze also sync "
        "bronze → 01_transcripts/ first. Falls back to YouTube captions when missing on disk.",
    )
    parser.add_argument(
        "--no-db-transcript",
        action="store_false",
        dest="use_db_transcript",
        default=True,
        help="Don't read transcripts from bronze_event_youtube_transcript first; use the "
        "on-disk cache / live YouTube captions instead (default: read from the DB).",
    )
    parser.add_argument(
        "--no-document-context",
        action="store_false",
        dest="use_document_context",
        default=True,
        help="Don't attach scraped agenda/minutes PDF text (bronze_meeting_document_text, "
        "matched by geoid+date) as supporting context for the analysis (default: attach).",
    )
    parser.add_argument(
        "--analysis-tier",
        choices=("light", "full"),
        default=os.getenv("ANALYZE_TIER", "light") or "light",
        help="light = lite prompt + policy_analysis_* stamps; full = deep Part 1 + "
        "policy_*_full_* stamps and *_full.json (#755). Env ANALYZE_TIER.",
    )
    parser.add_argument(
        "--full-filters",
        default=os.getenv("FULL_FILTERS", "") or "",
        help="Comma-separated eligibility keys for --analysis-tier full "
        "(has_decisions,interestingness,data_center). OR semantics. Env FULL_FILTERS.",
    )
    parser.add_argument(
        "--run-part-2",
        action="store_true",
        help="After Part 1, call API with policy_analysis_part_2.md and write *_report.md",
    )
    parser.add_argument(
        "--part-2-only",
        action="store_true",
        help="Skip Part 1; generate *_report.md from existing *_analysis.json in output dir",
    )
    parser.add_argument(
        "--force-reports",
        action="store_true",
        help="With --part-2-only: regenerate (and re-bill) reports that already exist on disk. "
        "Default: skip an analysis whose 03_reports file exists and is non-empty.",
    )
    parser.add_argument(
        "--latest-only",
        action="store_true",
        default=True,
        help="With --part-2-only: one analysis per video_id (newest mtime). Default: true.",
    )
    parser.add_argument(
        "--all-analysis-runs",
        action="store_false",
        dest="latest_only",
        help="With --part-2-only: process every *_analysis.json (including older duplicates).",
    )
    parser.add_argument(
        "--geocode-places",
        action="store_true",
        help="After Part 1, geocode places[] via Nominatim (~1 req/s; Tuscaloosa bias for municipality_0177256)",
    )
    parser.add_argument(
        "--prompt-part-2",
        type=Path,
        default=DEFAULT_PROMPT_PART_2,
        help="Smart Brevity markdown prompt (default: policy_analysis_part_2.md)",
    )
    parser.add_argument(
        "--part-2-model",
        default="",
        help="Model for Part 2 (default: same as --model / GEMINI_FLASH_LITE_MODEL); a deepseek-* model routes to DeepSeek instead of Gemini",
    )
    parser.add_argument(
        "--no-validate-mermaid",
        action="store_true",
        help="Skip Mermaid parse check after writing Part 2 reports",
    )
    parser.add_argument(
        "--no-speaker-hints",
        action="store_true",
        help="Skip contacts.json speaker directory",
    )
    parser.add_argument(
        "--diarize",
        action="store_true",
        help="Run WhisperX diarization and merge labels into caption segments",
    )
    parser.add_argument("--audio-path", default="", help="Local Opus/MP3 for diarization")
    parser.add_argument(
        "--audio-root",
        type=Path,
        default=DEFAULT_YOUTUBE_AUDIO_ROOT,
        help="Search root when --audio-path omitted",
    )
    parser.add_argument("--whisper-model", default="small", help="WhisperX model size")
    parser.add_argument(
        "--device",
        default=os.environ.get("WHISPER_DEVICE", "cpu"),
        choices=("cpu", "cuda"),
    )
    parser.add_argument(
        "--skip-legislation-enrich",
        action="store_true",
        help="Skip post-Part-1 legislation ref validation and agenda→leg_id mapping",
    )
    parser.add_argument(
        "--persist-bronze",
        action="store_true",
        help="Upsert bronze.bronze_bills / item legislation links after Part 1 (needs migration 018)",
    )
    parser.add_argument(
        "--no-db-events",
        action="store_true",
        help="Disable best-effort recording of analysis/report outcomes onto "
        "bronze_event_youtube (also via POLICY_RECORD_DB_EVENTS=0; needs migration 083)",
    )
    parser.add_argument(
        "--stop-on-quota",
        action="store_true",
        help="With --from-bronze: re-raise a pool-wide daily-quota wall "
        "(GenAIDailyQuotaGiveUp) instead of logging-and-continuing, so a model-cycling "
        "driver can rotate models / wait for the Pacific reset (default: off)",
    )
    return parser


def main() -> None:
    from core_lib.redact import install_log_redaction

    install_log_redaction()  # no credential in any log line of this run (#882)
    parser = build_parser()
    args = parser.parse_args()
    try:
        run_pipeline(args)
    except GeminiBillingExhausted:
        # One line and exit 4, so the crawl script stops the stage instead of trying every jurisdiction (#773).
        print(BILLING_EXHAUSTED_MESSAGE, file=sys.stderr)
        raise SystemExit(BILLING_EXHAUSTED_EXIT_CODE) from None


if __name__ == "__main__":
    main()
