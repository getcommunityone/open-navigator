---
pr: 4408
branch: feat/4400-town-coming-up
title: "feat(town): show a town's next meetings on its Meetings tab, with add to calendar"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent review against .claude/review-rubric.md)
head_sha: f95189a98a349748538db51142d052792fd27e4c
verdict: approve-with-nits
---

# PR Review: a town's next meetings on its Meetings tab

## Summary

Closes #4400. New `GET /api/places/{jurisdiction_id}/upcoming-meetings` lists a town's posted meetings and hearings
from `public.topic_upcoming` once each (one per `item_key`, then one per body and day), soonest first. The town
Meetings tab opens with "Coming up in <town>", each line with the existing Add to calendar / Send to someone buttons.

## Checked

- **No fabricated data:** only rows a source posted; a town with none gets "No upcoming meetings on our records for
  <town>." (Banks, AL in the browser). Canceled meetings stay, marked, with no calendar button.
- **Public schema only:** reads `public.topic_upcoming` and `public.jurisdictions` through `place_by_id`.
- **Errors:** a database failure answers 500 with a fixed message and logs only the error type (test checks no detail
  leaks). Bad id 422, unknown place 404, limit bounded 1–50.
- **Cache:** listed in `SHORT_GET` because it moves with today's date; the allowlist test passes.
- **Conversions:** reuses `MeetingActions`, so `add_to_calendar` and the share events fire as on topic cards.
- **UX:** one section, one list, plain words; 44 px targets; no sideways scroll at 320/390/1280; axe clean on the
  section. Docs updated (meeting actions page, site map).
- **Neutrality/privacy:** public meetings of governments only; no person data.

## Nits

- No index on `topic_upcoming.jurisdiction_id`: about 0.5 s on 70,000 rows locally. Worth an index in the model if
  the table grows.
- `asUpcomingItem` sets `match_basis: 'official_notice'` for every row; the field only feeds analytics labels here.
- The front page's "Coming up" still reads the weekly edition, so it can show fewer meetings than the tab.
