---
pr: 3565
branch: docs/3559-voiceprint-law
title: "docs(privacy): document voiceprint law and limit voice fingerprints to public officials"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code), over the github-actions heuristic review
verdict: approve-with-nits
---

# PR Review: docs(privacy): document voiceprint law and limit voice fingerprints to public officials

## Summary
Docs-only PR. It adds `web_docs/docs/development/voice-fingerprints-and-biometric-law.md` (the owner's rule, the
biometric and comprehensive privacy laws that cover voiceprints, a 51-row per-state table, and the steps before any
state is fingerprinted), links it from `privacy-and-data-ethics.md`, and adds the owner's "Voice fingerprints: public
officials only" bullet to `AGENTS.md`. The legal statements were checked against the skeptic pass: confirmed claims
are stated, wrong ones use the correction (Clearview consent order May 11, 2022; WA "commercial purpose" is
marketing-only; Colorado numbering (2.5)/(2.4); Maryland's capability test and both consumer exclusions; Montana and
Indiana nonprofit coverage), and unverified ones say "not confirmed". One gap found in review was fixed in the PR
(df9934d95). Approve with nits.

## Scope of Change
- Files changed: 4 (+390 / -0), including this review file
- Areas touched: web_docs, agents
- Commits:
  - 612f1ab79 docs(privacy): document voiceprint law and limit voice fingerprints to public officials
  - 7e97aa67f docs(pr-3565): auto-write rubric review [skip review]
  - df9934d95 docs(privacy): note that matching a voice measures it first, so ask counsel before speaker-ID touches public comment
- Range reviewed: `cbb66b528..df9934d95`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Documentation Build (Docusaurus) | pending at review time; watched before merge |
| Frontend Build (TypeScript + Vite) | pending at review time; watched before merge |
| Backend Tests (Python) | pending at review time; watched before merge |
| API Types (OpenAPI -> TypeScript) | pending at review time; watched before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (pre-commit secret hooks passed; no keys, tokens or URLs with credentials).
- Fabricated data in a served path: clean. No `api/` or `web_app/src/` change. Dollar figures in the page are statutory
  amounts quoted from the cited statutes.
- Personal data: clean. No person is named apart from judges in cited cases and the rule's own "public officials only".
- Destructive or bulky data changes: clean.

## Strengths
- Every per-state row defaults to blocked; nothing reads as permission.
- Claims are scoped to what was checked, with "not confirmed" where the research rests on trackers.
- The AGENTS.md text matches the owner's wording and sits where it was asked, with nothing else changed.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Fixed in this PR. `voice-fingerprints-and-biometric-law.md`, "Before we fingerprint a state", step 2: the first
  draft said an unmatched voice "stays unnamed, and no template is kept", but matching against an officials-only
  registry measures every voice first, residents included. Verified by reading the step against BIPA's definition of
  "biometric identifier" and the rule "never residents". Fix (df9934d95): the page now says whether that brief
  measurement counts as collecting a voiceprint is not confirmed, and to ask counsel before any speaker-ID run touches
  meetings with public comment.

### 🔵 Nits / suggestions (Minor)
- The page is not in the Docusaurus sidebar. Neither is `privacy-and-data-ethics.md`; both are reached by link, so
  this matches the existing pattern.
- The Jira subtask for #3560 appears twice in the `tracker_sync` output (SCRUM-2339 printed, SCRUM-2345 in the issue
  body), likely a parallel sync. The page links SCRUM-2345, the one on the issue. Worth a look in Jira for a duplicate.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/3559-voiceprint-law`; `Closes #3559`, `Refs #3560`; both issues have the four parts |
| Conventional Commits | Yes | Co-author trailer on agent commits |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No code |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | Under `web_docs/docs/development/`, kebab-case, frontmatter; no new root `.md` |
| Telemetry and logging | n/a | |
| Tests | n/a | Docs and rules only |
| Shared libraries | n/a | |

## Test Coverage
Docs-only. Run locally: `pytest tests/test_gpu_rules.py` (reads `AGENTS.md`), 1 passed; a scan of the new page for
MDX-breaking characters (`<`, `{`, `}`) found none; the per-state table has 51 rows. The Documentation Build in CI is
the real check for the page.

## Verdict
approve-with-nits. Merge once the required checks are green on the head commit.
