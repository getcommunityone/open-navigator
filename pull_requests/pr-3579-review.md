---
pr: 3579
branch: feat/3556-meeting-digest
title: "feat(llm): Haiku meeting digest of every text transcript (#3556)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code), each finding traced in the code
verdict: approve-with-nits
---

# PR Review: feat(llm): Haiku meeting digest of every text transcript (#3556)

## Summary
Adds `python -m llm.claude.meeting_digest` (estimate, submit, collect, ensure-tables): one Haiku 5.5 request per text
transcript through the Message Batches API, with structured JSON output, thinking off, effort low and a cached system
prompt, under a hard `--cap-usd`. Every answer is checked in code (schema, verbatim quotes, resident names cut to
"First L." / "a resident", minors and addresses dropped) before it lands in `bronze.bronze_meeting_digest`; dbt staging
and two gold marts with PK/FK constraints read it. Nothing is served and no paid call was made. It works end to end on
the local warehouse with empty tables, and the free estimate and the dry run ran on real selections. Verdict:
approve-with-nits; the nits matter only when the digest is served.

## Scope of Change
- Files changed: 15 (+~3,000 / -0) before review fixes; areas: packages, dbt_project, prompts, web_docs
- Areas touched: packages / dbt_project / web_docs
- Commits: c561f8ce9 feat(llm): Haiku meeting digest of every text transcript (#3556); dc13c3118 docs(pr-3579): auto-write rubric review; plus this review commit (fixture name, prompt example)
- Range reviewed: `origin/main...feat/3556-meeting-digest`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Documentation Build | pass |
| CodeQL / Analyze | pass |
| Backend Tests | pending at review time (local `pytest packages/llm/tests`: 892 passed) |
| Frontend Build | pending (no frontend change) |
| API Types | pending (no API change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, passwords or credentialed URLs; the DB URL is read from the environment at run time.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change; the cost figures in the docs are measured
  (`estimate`, count_tokens, 2026-12-14) and say so.
- Personal data: clean after one fix. The test fixtures first used a resident's full name taken from a competitor's
  card; replaced with a made-up name ("Jordan Sample") and the prompt's example with "Pat R.". Gold quotes are not
  served; the marts are not in `publish_public_serving`.
- Privacy and data ethics: the prompt asks for no sensitive trait, forbids quoting children, students and anyone about
  their own health, immigration or criminal record; code drops a statement whose speaker looks like a minor and
  shortens every non-official name.
- Destructive data changes: clean. `CREATE ... IF NOT EXISTS` only; nothing deleted.

## Strengths
- Cost guard is conservative and testable: projection, `plan_batches` stops before the cap, and each batch is checked
  again against spent + reserved right before `batches.create`.
- Pay once: a meeting answered (any billed status) or waiting in an uncollected batch is never selected again;
  verified against the local warehouse in a rolled-back transaction.
- Selection rewritten from an OR inside NOT EXISTS (minutes) to equality anti-joins (13 s for all 290,314 rows).
- Usage is logged only after the commit, so a re-run never double-counts tokens.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/claude/meeting_digest.py` `clean_speaker`: a speaker the model labels `official` or `staff`
  keeps the full name as heard, so a resident mislabelled as an official would keep a full name in gold. Not served
  today; the serving step should confirm officials against the roster, as `meeting_reading_side` does.
- Quotes can still contain a third person's name spoken inside the quote. Gold only; the docs and the mart header say
  the `meeting_reading_name_filter` allowlist must be applied before serving.
- `cost_usd` uses `meeting_pass2.cost_usd`, which rounds to 5 decimals ($0.00001); over 230,000 rows the error is
  unbiased and under about $1.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3556 with the four parts, `Story: CIV-6.2`, filed in Jira (SCRUM-2336); branch `feat/3556-meeting-digest`; `Closes #3556` |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `python -m llm.claude.meeting_digest`; nothing in `scripts/` |
| dbt for transformations | Yes | Python stores the checked JSON; all JSONB extraction is in `stg_meeting_digest*` |
| Naming | Yes | `state_code` and `state`; no dim/fact names |
| Keys | Yes | PK and FKs declared and enforced in Postgres (checked in `pg_constraint`) |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | no UI |
| Docs | Yes | `web_docs/docs/development/meeting-digest.md`, linked from two pages |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | 33 new tests, no network |
| Shared libraries | Yes | new module only; `packages/llm` suite and dbt governance tests run |

## Test Coverage
New `packages/llm/tests/test_meeting_digest_3556.py` (33): seeds and prompt building, request params, schema
validation, verbatim quote check, privacy guard (parametrized), clean_digest counts, long-transcript cut, projection,
cap guard, batch planning, selection SQL, batch result rows (ok, invalid, max_tokens, errored). Run locally:
`pytest packages/llm/tests` 892 passed; root dbt tests 116 passed; `models.odcs --check` current; `dbt compile`, `seed`,
`run` and `test` (42) on the new models passed on the local warehouse. Not covered by tests: the live Batch API calls
(no paid calls in this work); the code path mirrors `llm.openpublica.rewrite`, which has run in production.

## Verdict
approve-with-nits. Merging starts no compute: a run starts only when a person runs `submit`.
