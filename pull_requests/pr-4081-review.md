---
pr: 4081
branch: fix/1281-hide-passage-speakers
title: "fix(api): clear a passage speaker's name when they ask to hide it"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(api): clear a passage speaker's name when they ask to hide it

## Summary
A hide or remove on a self-introduction (`speaker_claim.comment_source = passage_speaker`, keyed by `meeting_passage_speaker_id` or `meeting_speaker_intro_id`) clears `speaker_display_name` and `speaker_role` on the topic story map, the data-center mention cards, the place meetings list, and What was said. Pending and approved both clear the name; a rejected request does not. Quoted-comment hides still wait for approval. The tests cover the two endpoints named in #1281, plus the place list and the claim source. Verdict is approve-with-nits: the name is cleared, and two small gaps stay in the nits.

## Scope of Change
- Files changed: 10 (+243 / -24, excluding generated files)
- Areas touched: api / web_docs / packages (Neon migration SQL only)
- Commits: dc12547c0 fix(api): clear a passage speaker's name when they ask to hide it
- Range reviewed: `e4c39dc60f458b5a2745ef282fea64de5fa674d4..dc12547c099284350e275704bc4feacad8f752cc`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not read at authoring; one check after this file is pushed |
| Documentation Build | not read at authoring; one check after this file is pushed |
| Backend Tests | not read at authoring; one check after this file is pushed |
| API Types | not read at authoring; one check after this file is pushed |
| PR conventions | not read at authoring; one check after this file is pushed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens, or credentialed URLs in the diff. The pre-commit secret scan passed.
- Fabricated data: clean. No civic or dollar figures were added to a served path. Test names are stand-ins already used by these tests.
- Personal data: clean. The change stops serving a name. It does not log the name, the note, or an email. The hide row stays the existing `speaker_claim` table.
- Privacy and data ethics: clean. A hide or remove is honoured without adding traits, contacts, or a fuller name. Comment hides are unchanged.
- Destructive data: clean. Migration 126 replaces a check constraint and does not delete rows. It is not applied here.

## Strengths
- The lookup is a separate query. A missing `speaker_claim` table leaves the mart's name in place instead of failing the page.
- A missing `meeting_passage_speaker` table does not block a claim on a quoted comment.
- The store key is the passage id or the introduction id, so one introduction hide covers every passage that uses it.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/topics.py` What was said: the name is cleared in Python after the SQL ranks the row. `with_person` and `said_rank` can still count that meeting as having a named person. Verified by reading the CTE (`has_person`) and the blanking just before `said_meeting`. The card itself gets a null name and role. A later change can exclude hidden ids inside the CTE once every serving database has `speaker_claim`.
- Story-map quote cards still send a comment id from Is this you?, not a passage-speaker id. A resident files this hide through `POST /api/people/comments/{id}/claim` with that id. The button is the rest of #1064, not this contract.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1281-hide-passage-speakers`. PR says `Closes #1281`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | `fix(api): clear a passage speaker's name when they ask to hide it` |
| No fabricated data | Pass | Scan above |
| New Python in `packages/` | Pass | Helper is API serving code in `api/speaker_hide.py`. Nothing added under `scripts/`. |
| dbt for transformations | Pass | No SQL transformation in Python. The hide is an app-table lookup. |
| Naming | Pass | No new `dim_`/`fact_` names. No new year column. |
| Keys | Pass | No new served mart. |
| Calendar years | Pass | Not touched |
| Scope label matches filter | Pass | Not a filter change |
| Match evidence on filtered tiles | Pass | Not a search change |
| Docs | Pass | `people-claim-and-privacy.md` and `speaker-names-from-self-introductions.md` |
| Telemetry and logging | Pass | Span `speaker_hide.lookup` records counts only. Loguru on a missing table. Names are not logged. |
| Tests | Pass | Hide on `/states` and meeting-mentions, place meetings, and the claim source |
| Shared libraries | Pass | No `packages/` library change. API tests listed below were run. |

## Test Coverage
`pytest tests/test_api_passage_speakers.py tests/test_api_speaker_claims.py tests/test_api_topic_said.py tests/test_api_topic_meetings_by_place.py tests/test_api_data_center_meeting_mentions.py` — 115 passed. The warehouse was not queried. Migration 126 was not applied.

## Verdict
approve-with-nits. Nothing blocking. Merge only after the required checks are green on the latest commit.

## Update 2026-12-16 (after merging main)

- Merged `main`: kept its approved hide/remove on quoted comments (#1064) beside this PR's immediate clearing of self-introduction names.
- The migration is now 126, because `main` took 125 (`125_city_questions.sql`). It is still not applied; until it is, storing a hide on a self-introduction is refused by the old check constraint.
