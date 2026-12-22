---
pr: 4671
branch: feat/3064-openpublica-speaker-intros
title: "feat(speakers): link Open Publica data-center quotes to YouTube and keep speaker roles"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: research subagent (read-only)
verdict: approve-with-nits
---

# PR Review: feat(speakers): link Open Publica data-center quotes to YouTube and keep speaker roles

## Summary
Adds `--openpublica-only` to `ingestion.youtube.speaker_intros` so Open Publica transcripts can be scanned without re-scanning YouTube captions, links Open Publica data-center quote cards to matching YouTube recordings via `jump_url` (keeping `video_url` as the Open Publica citation), and preserves `speaker_role` when no speaker name is on file while blocking `suppressed` speakers in both SQL and Python.

No Blocking defects and no privacy leaks. All Should-fix items from the read-only review were addressed in the follow-up commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** Clean.
- **Fabricated data in a served path:** Clean.
- **Personal data / Privacy and data ethics:** Clean. `suppressed` speakers are blocked in both SQL (`s.speaker_kind IS DISTINCT FROM 'suppressed'` outside the `OR`) and Python (`_mention_extras`, `speaker_fields`). `without_hidden_speakers` already drops full rows for `#1281` hide/remove claims.
- **Nonprofit and neutral:** Clean.
- **Destructive or bulky data changes:** Clean.

## Findings & Resolution

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Missing edge-case tests (Fixed).**
   - Added tests in `tests/test_api_data_center_meeting_mentions.py` for negative `start_seconds`, `start_seconds=None`, non-YouTube `youtube_id`, `meeting_openpublica` `UndefinedTableError`, and `MENTION_INTRO_SPEAKER_SQL` suppression guard.
   - Added tests in `tests/test_api_passage_speakers.py` for `speaker_fields` role-without-name, `suppressed` speaker blocking, and SQL suppression guards across `_PASSAGE_SPEAKER_SQL`, `_TOPIC_PASSAGE_SPEAKER_SQL`, and `_DC_PASSAGE_SPEAKER_SQL`.
2. **Sibling query `_DC_PASSAGE_SPEAKER_SQL` out of sync (Fixed).**
   - Updated `_DC_PASSAGE_SPEAKER_SQL` to match `_TOPIC_PASSAGE_SPEAKER_SQL` and `_PASSAGE_SPEAKER_SQL`.
3. **Move `suppressed` check outside the `OR` for SQL defense in depth (Fixed).**
   - Updated `MENTION_INTRO_SPEAKER_SQL`, `_PASSAGE_SPEAKER_SQL`, `_TOPIC_PASSAGE_SPEAKER_SQL`, and `_DC_PASSAGE_SPEAKER_SQL` to use `AND s.speaker_kind IS DISTINCT FROM 'suppressed' AND (s.speaker_display_name IS NOT NULL OR s.speaker_role IS NOT NULL)`.
4. **Stale `DataCenterMeetingMention.jump_url` OpenAPI description (Fixed).**
   - Updated the field description and regenerated `web_app/src/lib/api.types.ts`.

### 🔵 Nits
- Whitespace-stripped `speaker_role` in `api/routes/data_centers.py` and `api/routes/topics.py`.

## Verdict
**`approve-with-nits`** — Ready to merge once required CI checks are green on the latest commit.
