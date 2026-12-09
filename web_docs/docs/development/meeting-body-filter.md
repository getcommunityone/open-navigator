---
title: Filter meetings by the body that held them
description: How each recorded meeting gets one body type (council, planning and zoning, school board ...) so a place's meetings and search can be filtered by it (#2821).
---

# Filter meetings by the body that held them

Issues: [#2821](https://github.com/getcommunityone/open-navigator/issues/2821) (data),
[#2822](https://github.com/getcommunityone/open-navigator/issues/2822) (API),
[#2823](https://github.com/getcommunityone/open-navigator/issues/2823) (site). Asked for by the owner on 2026-12-09.

## Why

A person looking at a place's meetings wants just the city council, or just the planning commission. Search should
offer the same choice once a place is picked. The sources name the body in different ways, and some don't name it at
all, so we map every source onto one short list.

## The body types

| `body_type` | Label | Covers |
|---|---|---|
| `council` | City or town council | city, town, village and borough councils, boards of aldermen, select boards, township committees |
| `county_commission` | County commission or board | county commissions, boards and councils, commissioners courts, fiscal courts |
| `school_board` | School board | school boards, boards of education, school committees |
| `planning_zoning` | Planning and zoning | planning commissions, zoning boards, boards of adjustment, historic and design review |
| `committee` | Committee | committees and subcommittees (a council's finance committee) |
| `board_of_health` | Board of health | |
| `parks_recreation` | Parks and recreation | |
| `housing_authority` | Housing authority | |
| `other_board` | Other board or commission | any other board, commission or authority |

"Board of commissioners", "board of supervisors" and "board of trustees" mean the county commission in a county, the
school board in a school district, and the council elsewhere (a township's supervisors, a village's trustees).

## Where the type comes from

The model is `meeting_body_type`: one row per recorded meeting (the same meetings `recorded_meeting_year` counts, via
`int_recorded_meeting`), keyed by `video_id`. Each meeting's candidate names are tried in this order, and the first one
that gives a type wins:

1. **LocalView**: its own `meeting_type`, a fixed list, mapped by the seed `meeting_body_type_localview`. UNKNOWN is
   skipped.
2. **Our analysed meeting**: `event_meeting.body_name` ("Milledgeville City Council").
3. **Open Publica**: the portal section the meeting sits under ("City Council", "Planning Commission").
4. **The meeting title**: "Planning Commission Regular Meeting".
5. **The YouTube catalog's rough type**: "City Council", "Board".

Every name except LocalView's goes through the seed `meeting_body_type_pattern`: ordered patterns, first match wins. A
pattern of type `none` catches portal and listing names ("Meeting Portal", "Boards & Commissions", "Agendas"). It
matches first and sets no type, so the next source decides. Each row keeps `body_name` (the text the type came from) and
`body_source`.

To change a mapping, edit the seed and its copy in `dbt_project/tests/fixtures/` (the unit tests read the copy).

## Coverage

On the local warehouse, 2026-12-09, before the title rules: 283,034 of 362,533 recorded meetings (78%) had a body from
LocalView, Open Publica or our analysed meetings. The PR for #2821 records the count after the title and catalog
fallbacks.

## Not here

- The API filter and the list of a place's bodies (#2822), and the dropdowns (#2823).
- `recorded_meeting_year` still has its own copy of the meeting catalog; moving it onto `int_recorded_meeting` is a
  follow-up.
