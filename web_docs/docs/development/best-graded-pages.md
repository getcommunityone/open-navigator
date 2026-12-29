---
title: Best graded page changes on main
sidebar_label: Best graded page changes
---

# Best graded page changes on main (#5402)

An automated grading loop tried changes to seven pages on older copies of `main`. The changes that helped were redone by
hand on the current `main`. This page records what they are and what was left out.

## What changed

| Page | Change |
| --- | --- |
| Home | Meeting cards show a key decision with its outcome and vote, when one is recorded. |
| Home, scoped to a town | One line says what the town's page holds. |
| Town front page | Latest meetings is a list: date badge, key decision, outcome and a link to the records. |
| Town Meetings | A search box over the past meetings, placed above the long list of decided items. |
| Data stories | Leads with a chart of each topic's share of recorded meetings. |
| Our Town Weekly | A place's edition lists the week's decisions under a heading that counts those rows (#5386). |
| Search | The heading says what is searched and the button is labelled. |

## Date badges

`web_app/src/components/DateBadge.tsx` is the one date badge for meeting lists: month, day number and weekday, with the
full date and year for screen readers. It reads a date as a calendar day in UTC, so it can't move a day with the
reader's time zone, and draws nothing when there is no real date. The Open Publica list keeps a plain date, because that
source has a known date fault.

## Left out

- A map or a card grid on Home, which the owner decided against.
- Email fields shown before Subscribe is tapped, and any promise of an email: no weekly send is scheduled.
- Alert bands, extra subscribe boxes and duplicate rows of topic buttons.
- Numbers in headlines, and stat tiles that would not match the lists under them.
- Transcript samples on Search and video stills from the middle of a meeting, which could show private people.
- Board and topic filter buttons on town Meetings: their counts came from a sample of meetings, so they could not be
  relied on to match.
