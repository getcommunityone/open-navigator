---
pr: 6118
branch: perf/6116-fast-incremental-official-matcher
title: "perf(policy-questions): speed up local official-turn matcher and title-safe roster match"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: research-subagent
head_sha: afb615e4f
verdict: approve-with-nits
---

# PR Review: perf(policy-questions): speed up local official-turn matcher and title-safe roster match (#6116)

## Summary
Speeds up `llm.policy_questions.match_official_frames` with length-sorted transformer batching, SQL-side `min_words` pre-filtering, `--incremental` video+transcript skipping, `--chunk-videos` resumable saves with closed DB connections during CPU encoding, and title-safe roster matching in `leader_question_argument.sql`.

All Blocking and Should-fix items from the initial review were fixed on this branch:
1. Moved `ORDER BY t.video_id, t.turn_no` after dynamic `AND` filters in `build_load_turns_sql`.
2. Replaced unescaped `'%candidate%'` with `strpos(lower(coalesce(t.speaker_name, '')), 'candidate') = 0` so psycopg2 parameter binding works safely.
3. Scoped `--incremental` `NOT EXISTS` to both `bm.video_id = t.video_id AND bm.transcript_id = t.transcript_id`.
4. Updated SQL `min_words` split to `[^A-Za-z0-9']+`, skipped opening `write_conn` on empty chunks, and updated title stripping in `leader_question_argument.sql` to `btrim` first and handle stacked titles and trailing `pro tem`.
5. Added unit tests for SQL clause order, psycopg2 `%`-formatting safety, uneven `batch_size=3`, empty `[]` input, and `np.allclose` value preservation.

## Scans
- Secrets: clean
- Fabricated data: clean
- Personal data & privacy: clean
- Nonprofit & neutrality: clean
- Content safety: clean
- Destructive / bulky data changes: clean

## Findings
### 🔴 Blocking
None (both initial SQL bugs resolved).

### 🟡 Should fix
None remaining (transcript_id scoping, title regex stacking/`pro tem`, SQL tokenization, and empty-chunk skip resolved).

### 🔵 Nits
- `--chunk-videos` assumes transformer backend (under the TF-IDF fallback, per-chunk SVD basis would differ).
- Videos yielding 0 matches have no bronze rows and will be re-checked on subsequent `--incremental` runs.

## Verdict
`approve-with-nits` — ready to merge once required CI checks are green.
