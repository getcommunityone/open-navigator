---
pr: 4325
branch: docs/4301-credit-us
title: "docs(license): tell people how to credit CommunityOne Navigator"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (the authoring agent; no separate reviewer)
verdict: approve
---

# PR Review: docs(license): tell people how to credit CommunityOne Navigator

## Summary

Adds a "Credit us" section to the README, a `CITATION.cff` file, and the same wording on the two citation pages, all
linking to communityone.com. The license stays standard MIT; only the copyright holder's name changes, to the
nonprofit's name. No code changes.

## Scope of Change

- Files changed: 6, plus this review
- Areas touched: root files, web_docs
- Range reviewed: `2bdf86949..2c05b99a3`

## CI Status

Running when this was written. The PR merges only if every required check passes on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data: clean. `CITATION.cff` leaves out version and release date, since none is set.
- Personal data: clean. The author is the organization, not a person.
- Destructive data changes: clean

## Strengths

- Says plainly which part is a request and which part the license requires.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- Other docs pages still link to the repository's old address, which redirects. Fix them when they're next edited.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4301, four parts, story MAP-16.4 |
| Conventional Commits | Yes | |
| Docs | Yes | No new root `.md`; `brand-name.md` updated |

## Test Coverage

`cffconvert --validate` passes against CFF 1.2.0, and `tests/test_brand_name.py` passes (9). The docs build runs in CI.

## Verdict

**approve**
