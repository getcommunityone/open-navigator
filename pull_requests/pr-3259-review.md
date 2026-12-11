---
pr: 3259
branch: fix/3251-news-gate-city-names
title: "fix(news): a city or town name in a place phrase no longer fires the name gate (#3251)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: a0baa60ce27e232c5c7c147ddd1128411d24a45c
verdict: approve
---

# PR Review: fix(news): a city or town name in a place phrase no longer fires the name gate (#3251)

## Summary

Automated review (#648) for PR #3259 on `fix/3251-news-gate-city-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/macros/news_gate.sql`
- `dbt_project/tests/assert_news_gate_known_answers.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `a0baa60ce27e`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

- Privacy: a given name is excused only when it is part of a real city or town name of the story's state **and** that name sits in a place phrase. I removed "in" as a prefix, because "in Jackson Smith's yard" would have served a private person's headline. The withheld cases cover a person whose first name is also a city ("Jackson Smith …", four headlines), an unknown state, and a name that is not a place.
- Parity: the prefix list (city of, town of), the suffix list (city, council, commission, mayor, board, police, schools, planning) and the letters-only normalisation are the same in `news_gate.sql` and `core_lib.privacy.news_gate`.
- core-lib never queries the DB. The API caches place names per state for an hour, in one query per batch of missing states, reading `public.jurisdictions` (the governed layer). The test fake was updated so the existing route tests still pass.
- Checks: 148 pytest passed; dbt `assert_news_gate_known_answers` PASS; no model run. The search leg is filed as #3258 (it withholds more, so it is safe).

Verdict: approve.
