---
pr: 2243
branch: docs/2242-openpublica-minutes-check
title: "docs(openpublica): check the comparison against official minutes and price the full-analysis run"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (a docs-only change; the coordinator read every minutes text, decision row and summary cited)
verdict: approve
---

# PR Review: docs(openpublica): check the comparison against official minutes and price the full-analysis run

## Summary
This PR adds two sections to the Open Publica comparison page. The first checks 10 shared Tuscaloosa meetings
against the city's own minutes. The second estimates the cost of running our full analysis on the 63
light-analysed meetings. Every row in the minutes table was checked against the minutes text in
`gold.event_meeting_document`, our `event_decision` rows and Open Publica's Key Outcomes.

During review, five claims were found overstated or wrong and were corrected:
- four in the minutes section: a split-vote count, two vote-accuracy phrasings and an end-time gap;
- one in the cost section: the fallback cost was $10 to $15, recomputed as $5 to $10.

No model was called, and no resident names or addresses appear. Verdict: approve.

## Scope of Change
- Files changed: 1 doc (about +70 / -4), plus this review
- Areas touched: web_docs
- Commits:
  - d1f036c2 docs(openpublica): check the comparison against official minutes and price the full-analysis run
  - 1e18d2e4 docs(pr-2243): auto-write rubric review [skip review]
  - the fallback-cost fix and this review
- Range reviewed: `90c377eb..HEAD`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass |
| Write pull_requests/pr-N-review.md | pass |
| Required checks | rerun on the head commit; merge waits for them |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. There is no served-code change. Every count in the doc was read from the
  warehouse or the minutes text, and the cost figures are arithmetic on measured lengths and the rates in
  `prices.yaml`.
- Personal data and privacy: clean. The minutes name officials and applicants, and Open Publica names residents.
  The doc names no one; it says only "an appointee" and "the wrong commissioner".
- Destructive or bulky data changes: clean.

## Strengths
- The check uses the city's own record, not another model's judgement (`AGENTS.md`, "Context for models and
  agents": check against known answers).
- It reports the failures of both sides, including our reversed outcome.
- The cost estimate shows its inputs, gives a range, and names the key-credit risk.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None outstanding. Fixed during review: the fallback cost was stated as $10 to $15. Recomputed at $0.75 and $3.75
per million tokens, it is $0.07 to $0.15 a meeting, so $5 to $10 for 63 meetings.

### 🔵 Nits / suggestions (Minor)
- The action counts for each meeting ("about 20") are approximate on purpose: the minutes list grouped items such
  as "consent items a through o".

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2242 has all four parts; branch and `Closes` correct |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | Same governed page; frontmatter unchanged |
| GPU and paid compute | Yes | The paid run is described as waiting for the owner's yes |
| Others | n/a | No code |

## Test Coverage
This is a docs-only change. The figures were checked by rereading the sources and recomputing the arithmetic. The
Docusaurus build is left to CI.

## Verdict
Approve. Merge once the required checks are green.
