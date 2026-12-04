---
pr: 1816
branch: fix/1771-gate-ai-read-meetings
title: "fix(dbt): videos of channels flagged as not a government's never become served meetings"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(dbt): videos of channels flagged as not a government's never become served meetings

## Summary

Refs #1771. The rule that flags channels (junk, or not a government's) was copied into two models and missing from the AI-read meetings, so 73 meetings from 13 flagged channels were served. The PR changes four things:

- the rule now lives in two views;
- `event_meeting` and `event_analysis_provenance` leave flagged videos out;
- a data test reports any that remain;
- a package command removes the rows already served.

The reviewer ran the command's count queries read-only against the local warehouse and judged every table it touches, per row. It found nothing blocking and two things to fix, both now fixed on the branch.

**This PR waits for the owner's "merge"** (AGENTS.md): it ships a command that deletes warehouse rows.

## Checks

- `pytest packages/ingestion/tests/test_purge_gated_meetings.py`: 16 passed, with no database.
- `ruff`: clean.
- `dbt parse`: reported clean by the author. The reviewer found no dbt binary to re-run it.
- No `dbt run` or `test`, and no `--apply`, was run.
- The four required checks re-run on the head.

## Scans

- Secrets: clean.
- Fabricated data: clean.
- Personal data: clean.
- Destructive data changes: present by design, in the owner-run command. It has a dry run by default, one transaction, and refuses any target but the local one. It deletes only from `gold`; it never touches `bronze`, `intermediate` or `data/cache/`.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix: both fixed on the branch

1. **`events_text_search` was ungated and rebuilt in full**, so the cleanup's 3,349 removals there would have come back on the next build. It now anti-joins `int_youtube_gated_video`.
2. **The flagged set was recomputed in every statement under READ COMMITTED.** A verdict written mid-run could make one stage remove children of a meeting another stage keeps. The command now runs on one `REPEATABLE READ` snapshot.

### 🔵 Nits

1. **A URL with `?host=` or `?hostaddr=` passed the local check.** It is now refused, with a test. Fixed.
2. **The data test would fail every build until the cleanup.** It is now `severity='warn'`; raise it to error after the cleanup. Fixed.
3. **`event_organization` handling is inconsistent.** The command would remove an organization whose first or last meeting is gated, where the model nulls the pointer instead. The table has 0 rows today. The docs say to use `--skip-table` if that changes. Left.
4. **`--apply` has no confirmation prompt.** Left. The docs say to back up first and to read the dry run.

## Per-table judgement (from the review)

- Every table the command touches is keyed per decision, per meeting, or per video. A `video_id` is the YouTube id and is unique to one channel.
- No aggregate by place or topic is touched.
- All foreign keys onto `event_meeting` are NO ACTION, and children are removed first. A missed child fails the whole transaction.
- `event_documents` (3,207) and the transcript tables lose all of the 13 channels' transcripts, not only their meetings. That is consistent with the rule: those are not government recordings.

## Verdict

approve-with-nits. Merge on the owner's word.

The owner's steps after merge:

1. Wait until session 8d says its backup is done.
2. Run the dry run.
3. Run `--apply`.
4. Build the views.
5. Run the attribution repair's dry run, which should report 0.
6. Publish.
