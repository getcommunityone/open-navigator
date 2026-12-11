---
pr: 3149
branch: fix/3075-internal-meeting-links
title: "fix(web): meeting links on the data center page and Jev readings open our meeting page (#3075)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(web): meeting links on the data center page and Jev readings open our meeting page (#3075)

## Summary

These meeting links now open our own meeting page instead of YouTube in a new tab:
- On the data center page: "Watch at …", "Watch the meeting", the article's recording and the possible-recordings
  list. A new shared `MeetingLink` (a router `<Link>` to `internalMeetingUrl(url)`) does it.
- "Hear it" in Jev readings, which keeps `?t=` and sends `openpublica:` ids to their own route.
- A URL that isn't a meeting keeps its off-site link.

## Scope of Change

5 files, +76/-16: `MeetingLink.tsx` (new), its test, `JevQuestionReading.tsx`, `DataCenters.tsx`, and
`web_docs/docs/development/meeting-headline-links.md`.

## CI Status

Required checks were running at review time; merge waits for them. Agent run: vitest 186 passed and 0 failed (the new
test plus `src/lib`), and `tsc --noEmit` is clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none.
- Personal data: none.
- Destructive data changes: none.

## Verification against the issue

- The links the issue named are converted: lines ~524 and ~537, and ~947 (the possible-recordings list, checked against
  `DataCenters.tsx` at 5d75dae17). The article's recording link is the same kind of link and is converted too.
- `MeetingByVideo` handles a video we hold no meeting for. It shows the player and "No summary yet" rather than an
  error, so an internal link never dead-ends.
- The docs page lists the two surfaces, as AGENTS.md "Docs with the change" requires.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `MeetingLink` is a new component, where the issue's Contract said "no new names". It replaces four copies of the
   same ternary, so it's a fair exception, and the PR body names it.
2. The possible-recordings list is unreviewed. Opening one on our site shows it titled "Meeting recording" under a
   "Meeting" label, which says a little more than "not yet reviewed". The issue asked for this link to stay internal,
   so it's left as is. A later change could pass a "not reviewed" note through.
3. The tests render `HearIt` and `MeetingLink` directly, not the whole data center page.

## Verdict

**approve-with-nits**
