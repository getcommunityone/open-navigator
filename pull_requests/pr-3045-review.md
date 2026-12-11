---
pr: 3045
branch: fix/3043-jev-no-public-questions
title: "fix(llm): Jev stops asking whether and how the public spoke"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: two python-packages-specialist subagents (completeness, correctness) and the coordinator, who verified each finding
verdict: approve-with-nits
---

# PR Review: fix(llm): Jev stops asking whether and how the public spoke

## Summary
The PR stops every Jev screen from asking whether the public spoke on a topic and which side they took:
- `public_presence` and `public_balance` (v4 propositions);
- `dc_public_lean` (data-center screen and the Open Publica screen, which reuses it);
- `public_lean` (v1 topic lean).

It keeps each `question_version` exactly as on `main`, so no meeting is re-read or paid for again, and stored outcome
and officials readings stay current. The first review pass found that the paid fixture harness (`validate_propositions`)
still sent the public axes. That was fixed on the branch in `cbe0eec62`, with a test that fails on the old code. Two
dbt marts read the now-NULL public lean in a way that matters. That is served-data logic and is added to #3044, the
serving issue, with its own done-when line. Verdict: approve with nits.

## Scope of Change
- Files changed: 13 (+330 / -11, excluding the review file)
- Areas touched: packages (llm), web_docs
- Commits:
  - 90c2a9bb0 fix(llm): Jev stops asking whether and how the public spoke
  - 3628e0af1 docs(pr-3045): auto-write rubric review [skip review]
  - cbe0eec62 fix(llm): the paid fixture harness leaves out the retired public axes, and pin every screen version
- Range reviewed: `01d56bae6..cbe0eec62`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | success on 90c2a9bb0; re-running on cbe0eec62 |
| Documentation Build | success on 90c2a9bb0; re-running on cbe0eec62 |
| Backend Tests | running |
| API Types | running |
| PR conventions (linked issue) | success |
| CodeQL | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff.
- **Fabricated data in a served path:** clean. No change to `api/` or `web_app/src/`. New rows store NULL for the
  public lean, not a stand-in label.
- **Personal data:** clean. No personal data. The Athens example cites a public meeting video id only.
- **Destructive data changes:** clean. No SQL, migration or deletion. Bronze rows are kept. Checked by reading the
  diff: the repo's guard hook blocks the keyword grep.

## Strengths
- Small, targeted change. `questions_for(public=False)`, `ASKED` and `asked_questions` leave every other question's
  wording untouched (tested).
- Every version is pinned against `origin/main` values, computed from an extracted copy of `main`:
  - all 178 proposition versions (one hash);
  - the data-center screen;
  - the Open Publica screen;
  - all topic-lean versions.
- Absence stays NULL end to end:
  - `public_lean()` returns `None` with no answers;
  - the stores make no rows for missing axes;
  - staging uses `nullif` and null-safe casts.
- The decision is written down in `web_docs/docs/development/jev-what-it-is-trusted-for.md`, with the evidence and a
  rule for trusting any future Jev job.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed on the branch:** `packages/llm/src/llm/typesafe/validate_propositions.py:299`. A live run sent the
  `public_presence` and `public_balance` fixture questions to Jev. Verified: `build_request` calls `questions_for` with
  the default `public=True`, and `run_live` sends it. `main` now drops `RETIRED_AXES` items before estimating, sending
  and scoring. Covered by `test_validation_harness_does_not_send_or_price_public_axes`, which fails on the old code.
- **Tracked in #3044 (comment of 2026-12-10):** two marts misread a NULL public lean.
  - `dbt_project/models/marts/topic_meeting_lean.sql:220`: `coalesce(public_lean, 'did_not_speak')` reads NULL as
    "the public didn't speak", so `official_action` gives for/against.
  - `data_center_meeting_lean.sql:194`: every NULL goes to `official_action = 'none'`.

  Verified by reading both lines. This affects only rows written after this PR:
  - topic lean: only when someone runs it by hand;
  - data-center screen: from the news-lead crawl.

  It is served-data logic, which #3044 reworks with the public columns, so it isn't fixed here.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/typesafe/screen_propositions.py:189` passes `balance=False`. That's harmless: balance only
  matters inside the public block, and the comment says so. Kept.
- Fixed on the branch: the stale module docstring (`screen_propositions.py:18`) and the decision page's "all three",
  which now says every screen and names the Open Publica hash.
- The v4 `PREAMBLE` still describes "the public" in every request. Editing it would move every version. The decision
  page records this cost.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3043-…`, `Closes #3043`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer on the agent commits |
| No fabricated data | ✅ | NULL, not a label |
| New Python in `packages/` | ✅ | Nothing in `scripts/` |
| dbt for transformations | ✅ | No SQL logic added in Python |
| Naming / Keys / Calendar years | n/a | No models changed |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | New kebab-case page with frontmatter under `web_docs/docs/development/`; dated notes on three pages |
| Telemetry and logging | ✅ | loguru for the harness skip line |
| Tests | ✅ | 10 tests in `test_jev_no_public_questions_3043.py`; the harness and topic-lean tests fail on the old code |
| Shared libraries | ✅ | `pytest packages/llm` passes (789), as do the dependents `packages/ingestion` `test_news_crawl_leads.py` and `tests/test_load_tab_counts_823.py` (47) |

## Test Coverage
New tests:
- each screen's sent questions have no public key: propositions, `episode_requests`, the data-center `screen_transcript`
  call path, the Open Publica `questions_for`, and topic lean through `screen_topic_transcript`;
- the other questions' wording is unchanged;
- new rows store NULL;
- the harness leaves out retired axes;
- all four versions are pinned.

Run locally:
- `pytest packages/llm`: 789 passed;
- the dependents: 47 passed;
- `ruff check` on the changed files: clean, apart from three findings already on `main` in untouched lines.

Not run: a local docs build (CI's Documentation Build passed on the first commit), and any Jev call. No paid API was
touched.

## Verdict
approve-with-nits. Nothing blocks. The remaining important item, the marts misreading NULL, is served-data logic and is
tracked in #3044. Merge once the required checks are green on the latest commit.
