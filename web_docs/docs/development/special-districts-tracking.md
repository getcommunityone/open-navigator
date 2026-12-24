---
title: Which special districts we track
description: "The rule for the special districts we match to meetings, decisions and boards: a website of its own and a function residents deal with. 10,361 of 39,313."
---

# Which special districts we track

Issue: [#2874](https://github.com/getcommunityone/open-navigator/issues/2874), epic
[#2870](https://github.com/getcommunityone/open-navigator/issues/2870). The owner asked on 9 December 2026 to track "the
ones that matter" among the 39,313 active special districts in the Census 2022 Government Units list.

## The rule

A district is tracked (`gold.special_districts.is_tracked`) when both are true:

1. **It has a website of its own** in the Census list (not a social or directory page, and not a URL shared by 3 or
   more units, such as a management firm's). Meetings, agendas, decisions and boards are found from the district's own
   site, so a district without one can't be matched yet.
2. **Residents deal with what it does.** Every Census function counts except cemeteries (02), miscellaneous
   commercial activities (03), corrections (04, 05), industrial development (41), mortgage credit (42), parking (60)
   and reclamation (86).

Result: **10,361 districts tracked.**

| Function | Tracked |
|---|---:|
| Local fire protection | 1,380 |
| Libraries | 1,336 |
| Soil and water conservation | 976 |
| Other multi-function (includes Texas municipal utility districts) | 947 |
| Housing and community development | 945 |
| Water supply | 689 |
| Parks and recreation | 637 |
| Sewerage | 406 |
| Sewerage and water supply | 363 |
| Hospitals | 344 |
| Health | 331 |
| Public mass transit | 287 |

Most tracked: California 1,258, Illinois 890, Colorado 560, Florida 557, Texas 541.

## Ranking the work

`full_time_employees` is the district's full-time staff in the latest Census employment survey (ASPEP) that covered it.
2,516 tracked districts have one, and 1,155 have 50 or more staff. ASPEP samples districts outside census years, so a
null means "not surveyed", not "no staff". It orders the work (meetings first for the largest), and it is never shown
as a ranking of districts.

## Why not other rules

- **All 39,313:** most have no website, so nothing could be matched, and many (drainage, cemetery, road districts) hold
  few public decisions.
- **Spending:** the Census finance survey's individual-unit file would rank by spending. It isn't loaded; if a
  website-less district turns out to matter, that is the next signal to add.
- **Staff count alone:** it covers only the sampled 4,390 districts and would leave out small fire and library
  districts that hold regular public meetings.

## Where it is used

Meetings (#2875), decisions and ballot measures (#2876) and [boards](../data-sources/special-district-boards.md) (#2877) start from the tracked districts, and the
districts join `jurisdictions` with this flag (#2880).
