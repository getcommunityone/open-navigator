---
pr: 3589
branch: feat/3566-side-reasons
title: "feat(topics): show why people were for or against a question (#3566)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (agent; no reviewer subagent available in this run), over the github-actions heuristic pass
head_sha: 0a84d142c
verdict: approve-with-nits
---

# PR Review: feat(topics): show why people were for or against a question (#3566)

## Summary

The PR adds side reasons end to end: one reason list (seeds `reason_family`, `question_reason` →
`topic_question_reason`), a text-only Haiku tagger with code checks (`python -m llm.claude.side_reasons`), a bronze
loader, `meeting_reading_side_reason` and `topic_place_reason` with declared keys, a 120-row check set with an 85%
agreement gate, reason fields on `/api/topics/{topic}/question-readings`, and a "Why people were against / for" block
on the topic card and the Divided popup. It also switches the meeting digest (#3556, merged today) to the same list and
makes "for" a real green, as the owner decided. Tests, typecheck, build, ODCS and a rolled-back SQL run all pass
locally. One defect found in review (a single applicant's reason could never show) was fixed in 39ae311b3. Verdict:
approve with nits.

## Scope of Change

- Files changed: 55 (48 excluding generated contracts, `api.types.ts` and this file; +3,763 / -124)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - cd6672542 feat(topics): show why people were for or against a question (#3566)
  - 9169cfbee refactor(llm): meeting digest reads the one reason list (#3566)
  - 90db57845 docs(pr-3589): auto-write rubric review [skip review]
  - 39ae311b3 fix(web): a single applicant's reason shows on its own line (#3566)
  - plus two merges (origin/main, and the bot's review commit)
- Range reviewed: `765b105b4..0a84d142c`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at writing; merge waits for green |
| Documentation Build (Docusaurus) | pending at writing |
| Backend Tests (Python) | pending at writing |
| API Types (OpenAPI -> TypeScript) | pending at writing (`npm run gen:api` locally after merging main: no change) |
| PR conventions | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens, passwords or credentialed URLs in the diff; pre-commit secret hooks passed.
- **Fabricated data in a served path:** clean. The UI shows nothing when `reason_list_version` is null, the place isn't
  comparable or no reason reaches 2 people; no fallback numbers. Stand-in rows live only in tests.
- **Personal data:** clean. Served quotes are `evidence_quote_served`, set only when found word for word in the served,
  name-filtered turn and holding no `[name]`; the raw quote stays in gold (public projection drops it). Residents show
  as "First L."; the applicant line shows no name. The check set's 120 quotes are served text: a scan for two-word
  capitalised names found only "City Council".
- **Privacy and data ethics:** clean. The tagger prompt says never to guess traits, health, religion, origin or
  motives; it tags what was said. No scraping, no contact.
- **Destructive or bulky data changes:** clean. Nothing deleted; the old `argument_reason` seed is disabled, not
  removed (the destructive-command guard blocked `git rm`). The check set is 120 rows.

## Strengths

- Every model answer is checked in code: off-list slugs become `other` and are reported, quotes not found verbatim are
  dropped, at most two reasons, `no_reason_given` only when none was given.
- Cost control matches the house pattern: `--cap-usd` with worst-case reservation, exit 2 at the cap, a free
  `count_tokens` dry run, resume by skipping tagged sides.
- Keys and FKs are declared for every new served table, including the self FK via post-hook to avoid a dbt cycle.
- One reason list for the site: the digest now reads it, so the two features can't drift apart.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **Fixed in this PR:** `web_app/src/components/home/sideReasons.ts` applied the 2-person minimum to the applicant's
  line too, so a single applicant (the usual case) never showed, against the owner's "The applicant said..." decision.
  Verified by reading `lines()`; fixed in 39ae311b3 with a test that uses a one-speaker applicant.

### 🔵 Nits / suggestions (Minor)

- `dbt_project/models/marts/topic_place_reason.sql`: carries `state_code` but not the full `state` name
  (`CLAUDE.md` naming asks for both). The API and UI only use `state_code`; add `state` when the mart is next touched.
- `dbt_project/seeds/argument_reason.csv` and `_schema_argument_reason.yml` remain in the tree, disabled. The owner can
  delete them; nothing reads them.
- The 14 starter-list questions have no check-set rows yet, so the 85% gate measures only the 9 curated questions; the
  doc says so. Label rows for them before trusting those reasons.
- Code identifiers keep the word teal (`tealShort`, `NEUTRAL_COLOUR_WORDS.teal`) while every reader-facing word says
  green; the colour doc records this.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3566-side-reasons`, `Closes #3566`; issue has the four parts and a Story line; Jira SCRUM-2350; follow-up #3581 (pass2-v4) filed with the four parts, Jira SCRUM-2361 |
| Conventional Commits | Yes | all commits typed and scoped, co-author trailer |
| No fabricated data | Yes | scan above |
| New Python in `packages/` | Yes | three `python -m llm.claude.*` CLIs; nothing in `scripts/` |
| dbt for transformations | Yes | JSON tag extraction in `stg_meeting_side_reason`; Python only calls the model, checks answers and loads bronze |
| Naming | Partly | no dim_/fact_; `state` missing beside `state_code` in `topic_place_reason` (nit) |
| Keys | Yes | PKs and FKs declared in `_schema_side_reasons.yml`; `topic_question.proposition_slug` made unique for the FK |
| Calendar years | n/a | no year columns |
| Scope label matches filter | Yes | reasons follow the chosen question and scope (national, state, county); none under All questions |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | new `side-reasons.md`; `map-colour-rule.md`, `meeting-digest.md`, `meeting-reading-tables.md`, `data-contracts.md` updated |
| Telemetry and logging | Yes | API path inside the route's existing span; CLIs log with loguru |
| Tests | Yes | 16+ tagger tests, 3 new API tests, 10 UI tests, colour-rule tests updated |
| Shared libraries | Yes | `packages/llm` tests (side reasons, digest) and `packages/datamodels` run |

## Test Coverage

Run locally on the branch:
- `pytest packages/llm/src/llm/claude/tests/test_side_reasons.py packages/llm/tests/test_meeting_digest_3556.py`: 49
  passed. `pytest tests/test_api_topic_question_readings.py`: 24 passed. `pytest packages/datamodels`: 38 passed.
  `python -m models.odcs --check`: current and valid. `ruff check` / `ruff format --check` on the new Python: clean.
- `npx tsc --noEmit`: clean. Full vitest before the main merge: 2,745 passed, 1 failed (stance colour assertion), fixed
  and re-run; `sideReasons.test.tsx` 10/10 after the applicant fix. `npm run build`: exit 0.
- `dbt parse`; `dbt compile` of the four new models; their SQL run on the local warehouse in a rolled-back transaction
  with stand-in tags: `topic_question_reason` 170 rows / 23 questions, `topic_place_reason` PK unique.
- `dbt ls --select topic_question_reason+ stg_meeting_side_reason+`: only the new models; `gold.topic_question` holds
  23 rows and 23 distinct slugs, so its new unique constraint holds.

Not covered: a real tagging run (needs the owner's yes) and the agreement score on real tags.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
