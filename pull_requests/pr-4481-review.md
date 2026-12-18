---
pr: 4481
branch: cursor/feat-4399-weekly-email-nickname-c8ad
title: "feat(newsletter): show approved place nickname in the weekly email"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cursor-cloud-agent (/pr-review)
head_sha: 1c7e77697b21de25f7cb16b949c3ed1742318481
verdict: approve
---

# PR Review: weekly email shows approved place nickname (#4399)

## Summary

Adds `PlaceWeek.nickname` from `place_nickname` and renders "Around [nickname]" under
the place title in the weekly email HTML and plain text, matching the town pages.
Offline unit tests cover with/without nickname and HTML escaping. **approve**.

## Scope of Change

- Files: `editions.py`, `weekly_render.py`, `test_weekly_email.py`, this review
- Areas: packages/core-lib
- Commits: feat(newsletter) + review

## CI Status

Pending on push; local tests 15 passed.

## Scans

- Secrets: clean
- Fabricated data: clean
- Personal / privacy: clean
- Nonprofit / neutral: clean
- Destructive data: clean

## Strengths

- Same column and wording as #4212 / places lookup.
- Missing `place_nickname` table does not break the email send path.
- Blank nicknames become `None` (no empty "Around " line).

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. Quiet places with a nickname use a multi-line layout; fine for Done when.
2. Email does not link the nickname to Wikidata (web does); issue only required the line.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Closes #4399; branch `cursor/feat-4399-…-c8ad` |
| Conventional Commits | ✅ | |
| Tests | ✅ | with/without nickname + escape |
| New Python in packages/ | ✅ | |

## Verdict

**approve**
