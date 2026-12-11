---
pr: 3277
branch: feat/3265-openpublica-summary-topic
title: "feat(dbt): tie Open Publica meetings to topics from their stored summary (#3265)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: claude (coordinator)
head_sha: afc577984241f26e319cdd2d3f5e381c3fe434f0
verdict: approve-with-nits
---

# PR Review: feat(dbt): tie Open Publica meetings to topics from their stored summary (#3265)

## Summary

Adds `int_openpublica_summary__topic` and the served `topic_summary_link`: curated-topic links found only in Open
Publica's stored meeting summary. They are kept out of `topic_transcript_link`, so shares, trends and maps are
unchanged, and are listed by a new `GET /api/topics/{id}/summary-meetings` route and a labelled section on the topic
meeting list.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Every row comes from a stored summary matched against curated phrases; test rows are
  marked as stand-ins and stay in tests.
- **Personal data:** passages are cut from the summary with its public-comment, hearing, testimony, forum and speaker
  sections removed; checked on the built table. Agenda items can still name a private applicant (e.g. a plat owner);
  `excerpt` is in the API's `TEXT_FIELDS`, so serve-time redaction shortens those to "First L.", the same as
  transcript passages.
- **Destructive changes:** none. Two new models; no existing table altered.

## Findings

- 🟡 **The #1136 false-hit rule doesn't reach summary links** (no Jev screen exists for them). Stated in the doc and
  the PR; precision rests on the curated phrases (30-link spot check mostly on topic).
- 🟢 **Rules followed:** PK and FKs declared; ODCS contract added; published with the same state filter as
  `topic_transcript_link`; trend-share rule respected by design; the doc is updated in the same PR.

## Verification

- CI on `afc5779`: Frontend Build, Documentation Build, Backend Tests and API Types pass.
- Local: `gold.topic_summary_link` 25,334 rows for 2026 (15,226 meetings), 21,970 with a passage, 0 overlap with
  `topic_transcript_link`. API tests: 18 passed. Vitest: 2 passed. `tsc --noEmit` clean.

## Verdict

approve-with-nits
