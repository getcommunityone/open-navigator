---
pr: 4680
branch: feat/3064-op-role-media
title: "feat(speakers): expose archive.org audio_url, county official match, and civic title roles (#3064)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 9b22c4ef9
verdict: approve-with-nits
---

# PR Review: feat(speakers): expose archive.org audio_url, county official match, and civic title roles (#3064)

## Summary
Adds nullable `audio_url` (strictly `https://archive.org/` media URLs, preserving `video_url` as the Open Publica citation) to `GET /api/data-centers/meeting-mentions` and `GET /api/topics/{id}/states` (`newest[]`), regenerates `web_app/src/lib/api.types.ts` (`+7` lines), adds `AND s.speaker_kind IS DISTINCT FROM 'suppressed'` defense-in-depth in `api/routes/topics.py` (`_SAID_CTE_TMPL`), expands `meeting_speaker_intro.sql` to match `office = 'county'` officials (with `"County of X"` / `"Parish of X"` normalization and `distinct on (p.person_id)`) and keep explicit civic/public-role `title_token` values (no courtesy or religious titles), adds unit tests for all API changes, scans the 136 served Open Publica transcripts, rebuilds `meeting_speaker_intro` + `meeting_passage_speaker` (`PASS=42`), and updates `web_docs/docs/development/speaker-names-from-self-introductions.md`. Dated Contract line for `audio_url` verified on #3064. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 8 (+212 / -26, including generated `api.types.ts` `+7`) + `pull_requests/pr-4680-review.md`
- Areas touched: api / dbt_project / tests / web_app (generated) / web_docs
- Commits: `b70039cf5` feat(speakers): expose archive.org audio_url, county official match, and civic title roles (#3064); `9b22c4ef9` Merge `origin/main` (PR #4676)

## CI Status
| Check | Status |
|---|---|
| Backend Tests (Python) | Pass (prior push; re-verify on final commit before merge) |
| API Types (OpenAPI -> TypeScript) | Pass (prior push; re-verify on final commit before merge) |
| Frontend Build (TypeScript + Vite) | Pass (prior push; re-verify on final commit before merge) |
| Documentation Build (Docusaurus) | Pass (prior push; re-verify on final commit before merge) |
| PR conventions / Trusted author / CodeQL | Pass (prior push; re-verify on final commit before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (all counts verified directly from live `dev` queries post-rebuild; test fixtures labeled as test rows).
- **Personal data / Privacy and data ethics:** clean. `suppressed` (students/minors/school boards) and `unrecognized` speakers remain nulled (`0` leaks in `gold.meeting_speaker_intro` and `public.meeting_passage_speaker`); `_SAID_CTE_TMPL` gains defense-in-depth `speaker_kind IS DISTINCT FROM 'suppressed'`; unmatched civic-title speakers stay `speaker_kind = 'resident'` with `"First L."`; religious titles (`pastor`, `rev`, `reverend`, `father`, `sister`, `brother`) and courtesy honorifics (`mr`, `mrs`, `ms`, `dr`) are excluded.
- **Nonprofit and neutral:** clean (no religious titles tied to people; neutral role/media metadata only).
- **Destructive or bulky data changes:** clean.

## Strengths
- Strict `https://archive.org/` allowlist in both `data_centers.py` and `topics.py` while keeping `video_url` as the citation page.
- `distinct on (p.person_id)` in `meeting_speaker_intro.sql` prevents PK duplication when an official holds both `government` and `county` rows.
- `audio_url` Contract change recorded as a dated line on #3064 and synced cleanly into `api.types.ts` (`+7` lines).
- Live `dev` dbt rebuild verified (`PASS=42 WARN=0 ERROR=0`), `0` suppressed/unrecognized leaks, `data-centers/meeting-mentions` OP names `3 → 37` (`playable` `28/132 → 127/132`), `topics/100001/states` OP `playable` `3/10 → 10/10`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- ~~Live `dev` warehouse rebuild (`hosting.dbt_guard`) pending~~ — **Resolved:** completed (`PASS=42 WARN=0 ERROR=0`), `0` suppressed/unrecognized leaks confirmed, and post-rebuild served counts added to the PR and doc.

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/meeting_speaker_intro.sql:155`: if a matched official has a null `o.title`, `speaker_role` stays null rather than falling back to an explicit civic `title_token`. Safe as-is; optional follow-up.
- `api/routes/topics.py`: `_OPENPUBLICA_MEDIA_SQL` uses `ILIKE 'https://archive.org/%'` while Python checks case-sensitive `startswith("https://archive.org/")` (fail-closed, harmless).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3064-op-role-media` (slug 13 chars <= 40); `Refs #3064`; Jira Attributes table (`MAP` / `MAP-1.1`); dated `audio_url` Contract line on #3064 |
| Conventional Commits | Yes | `feat(speakers): ...` |
| API types synced | Yes | Regenerated via `export_openapi.py` + `openapi-typescript` (`+7` lines) |
| Privacy & Neutrality | Yes | Excludes minors/school boards/religious titles; preserves `"First L."`; adds `_SAID_CTE_TMPL` suppressed filter |
| Docs | Yes | Updates `web_docs/docs/development/speaker-names-from-self-introductions.md` with post-rebuild counts and corrects stale `550` officials figure |
| Tests | Yes | Unit tests (`135 passed, 3 skipped`) + dbt build/tests (`PASS=42`) |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Python unit tests: `135 passed, 3 skipped`; `ruff check --select F,E9,W6` clean.
- dbt build & tests (`hosting.dbt_guard`): `meeting_speaker_intro`, `int_meeting_passage_speaker_input`, `meeting_passage_speaker` — `PASS=42 WARN=0 ERROR=0 SKIP=0 NO-OP=0`.
- Post-rebuild uncached API check: `data-centers/meeting-mentions` (`name` `6→40`, OP `3→37`, `role` `0→1`, `audio_url` `123/132`, `playable` `47→148/153`); `topics/100001/states` (`audio_url` `10/10` OP, `playable` `146→153/153`); `0` suppressed/unrecognized leaks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
