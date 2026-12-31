---
pr: 5936
issue: 5889
branch: feat/5889-agenda-items-on-next-meetings
title: "feat(meetings): coming meetings say what is on the agenda (#5889)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 7c3ce7dc5e0e858d0fe7f52e2ab6395087f35ec2
verdict: approve-with-nits
---

## What I checked

- Read the whole diff: the item rules (version 9), the `upcoming_meeting` mart and its macros, the API routes and `ComingAgenda`.
- Rebuilt locally: 52,170 agendas read again, then `upcoming_meeting` (50,026 rows) and `place_platform_meeting`: 50 passed, 0 errors.
- `test_agenda_items_5814.py` and `test_name_shapes_5889.py`: 169 passed. `test_platform_meeting_key_5716.py`: 13 passed. Web tests: 54 passed. GitHub's full suites pass.
- Read by hand: 40 items of each group (37 and 36 right, bar 36) and all 31 lines the address rule added. No private person's name and no home address.
- In a browser, as a reader who follows Mountain Brook, on a phone and a computer: the card shows the January 4 Planning Commission item.

## 🔴 Blocking

None.

## 🟡 Should fix

None in this change. The items refresh each night only once #5725 is on.

## Nits

- A name made only of ordinary words can still pass the rules. The page and the ⓘ don't claim otherwise, and every item is checked again when it is served.
- 4,322 of the 7,658 meetings of the next 14 days have no agenda on file and no earlier one to show.

## Privacy and safety

- A home address is cut off the end of an item. An item that opens with one, gives a home's lot number or names the person asking is left out.
- Items are the government's own words, with a link to the agenda. No stance is added.
