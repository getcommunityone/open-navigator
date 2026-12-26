---
pr: 5366
branch: feat/5365-decision-first
title: "feat(web_app): put the decision first on a decision page"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: coordinator (self-review by the authoring agent)
head_sha: 3e5cb2ffe3059a8ccca7bfb910eb7d815bb76fec
verdict: approve-with-nits
---

# PR Review: feat(web_app): put the decision first on a decision page

## Summary

The decision page now leads with outcome, headline, place, Watch and the decision, then the documents, a one-line AI note
and the neutral line, then everything it showed before. **The owner merges this one.** This is a self-review by the agent
that wrote the change, not an independent read.

## Scope of Change

- Web app: `DecisionDetail.tsx`, `AnalysisProvenance.tsx` (the opened panel is now its own component),
  `MeetingVideoContext.tsx` (a text link that opens the recording), and two test files.
- Docs: `decision-page-wording.md`, `reader-reports.md`. Three before/after pictures. No API, data or dbt change.

## CI Status

See the PR's Checks tab. Not run locally: the full type check, build and suites (`AGENTS.md`).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Every value shown comes from the record; a missing fact is left out.
- Personal data: clean. The pictures show a Bellevue City Council item with no person named.
- Neutral line: still visible text, word for word (`NEUTRAL_LINE`), under the decision.
- Destructive or bulky changes: none (three pictures, about 650 KB).

## Strengths

- The AI note still sits above Key Takeaways, so #4569's reason holds: a reader meets it before the longer AI sections.
- Checked on real records at 390x844: the 8 in the PR, and the 15 with the tallest estimated header, those with the
  headline drawn 18% wider. The lowest decision text start was 593px, clear of the bar at 718px.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. On a phone the AI note's row wraps, so "Report a mistake" sits on a second line.
2. The deferral notice now comes after the notes, not before Key Takeaways alone. The outcome chip at the top still says
   the item was deferred.
3. The headline font, Newsreader, is named in the page but never downloaded, so each device uses its own serif. That was
   so before this change.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | #5365, four parts, CORE-4.2, Jira SCRUM-3106 |
| Conventional Commits | Pass | |
| Docs with the change | Pass | The page records why #4569's order was replaced |
| Tests | Pass | Order, decision shown once, one-line note, details behind a tap, "What was discussed" |

## Test Coverage

63 files and 579 tests passed locally: the changed tests and the tests that read source files as text. Tapped in Chromium
at 390 wide: Details, Check the recording, Report a mistake. Not checked on a real phone or in Safari.

## Verdict

**approve-with-nits**
