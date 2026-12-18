---
pr: 4533
branch: feat/4231-openpublica-nightly-build
title: "feat(dbt): build the served Open Publica tables right after each nightly pull (#4231)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: f6642f4a39cf4d569c45ff57a8121e47ee4b8cad
verdict: approve
---

# PR Review: Open Publica nightly build (#4231)

## Summary

Adds a selector and a second user unit, started on the pull's success, that builds the 22 served Open Publica models
through the dbt lock. The build was timed once on the local warehouse: 15 minutes 41 seconds.

## Checks

- `dbt ls --selector openpublica_nightly` lists the same 22 models as the timed run; none is tagged
  `protected_after_drop`.
- The unit-file test passes (3 tests); ruff is clean.
- `dbt_guard` returns 75 (EX_TEMPFAIL) when it gives up on the lock; the unit counts that as success, so a busy night
  is a skip, not a failure, and a real dbt error still fails the unit.
- `OnSuccess=` needs systemd 249 or later; this machine runs 255.

## Rules

- Data: only named, unprotected models; no `+` selection (no-dbt-plus rule). No table is dropped by hand.
- Docs updated in the same PR (`web_docs/docs/data-sources/openpublica.md`).
- No paid compute, no publishing outside the repo.

## Nits

- Search and keyword topics still miss new transcripts until a full build; tracked as #4523, named in the docs.
