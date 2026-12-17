---
pr: 4182
branch: feat/4133-openpublica-six-topics
title: "feat(topics): read Open Publica residents' comments on six more launch topics' questions"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (Claude Code), self-review
verdict: approve-with-nits
---

# PR Review: Open Publica comments on six more launch topics

## Summary

Adds word patterns and a per-topic prompt for six launch topics, makes the data center topic total follow #4040's one
side per comment, and repairs four dbt unit tests that #4103 broke. Closes #4133.

## Scans

- **Secrets, fabricated data, destructive changes:** clean.
- **Privacy:** unchanged rules. Names and addresses are replaced before sending, possible minors and school boards are
  left out, and evidence stays out of `gold`. The prompt also forbids inferring housing status.
- **Paid compute:** the owner approved up to $6 on 2026-12-16; the run cost $3.52 and the pilot $0.05.

## Checks

- 111 reader, API and database tests pass. The new data center case fails without the model change and passes with it.
- 21 dbt unit tests on the two data center models pass. The full build of the nine models passed except the
  double-count check, which this PR's model change addresses.
- Entertainment keeps its prompt and version (pinned by a test).

## Findings

### 🔴 Blocking

None.

### 🔵 Nits

- The hand check was done by an agent, and the docs say so.
- Name redaction can replace ordinary words when the source's speaker name is a phrase ("data center" became "the
  speaker center" in one comment).
- "Mixed" is the weakest label on comments that sum up many speakers.
