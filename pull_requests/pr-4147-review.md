---
pr: 4147
branch: fix/4143-events-no-made-up-events
title: "fix(web_app): the Events page shows no made-up events and links to real meetings"
issue: 4143
reviewed_at: 2026-12-16
head_sha: a7fdcfc50679b7e0ab693692b69c84e56962c2ab
verdict: approve-with-nits
---

# Review of PR #4147

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, personal data, destructive data changes: none found.
- Fabricated data: this PR removes two made-up events from a served page. It adds none.

## 🔵 Nits
- `exploreActionPhases.ts` and `homeQuickNavFlyouts.tsx` still describe this page as "Agendas, dates, and how to attend". Those details are one tap further, on each topic's Coming up screen.

## Checks
- `Events.test.tsx`: 5 passed. `tsc` and `eslint`: clean.
- Both kinds of link opened pages with real meetings in a browser on the local API.
