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
6. **TypeSafe Jev fallback** (`jev`): when every deterministic source above is null, `stg_jev__meeting_body` (fed from
   `bronze.bronze_meeting_body_jev` by `python -m llm.typesafe.classify_meeting_body`) supplies a classification only when
   its `body_type` is not `unknown`, its `question_version` matches `jev_body_type_question_version` (default
   `2f41705cb516`), and its `body_type_confidence` meets `jev_body_type_min_confidence` (default `0.7`).

`classify_meeting_body` defaults to a dry run. `--apply` requires a positive `--max-usd` spending cap (#5305). Before
serving answers from a new question version, run `--for-calibration` on already-typed meetings and then `--calibrate`
(zero Jev calls) to measure accuracy across confidence floors.

Every name except LocalView's and Jev's goes through the seed `meeting_body_type_pattern`: ordered patterns, first match wins. A
pattern of type `none` catches portal and listing names ("Meeting Portal", "Boards & Commissions", "Agendas"). It
matches first and sets no type, so the next source decides. Each row keeps `body_name` (the text the type came from) and
`body_source`.

To change a mapping, edit the seed and its copy in `dbt_project/tests/fixtures/` (the unit tests read the copy).

## Coverage

On the local warehouse, 2026-12-09: **328,590 of 341,886 recorded meetings (96.1%) have a body type.**

| Source | Meetings |
|---|---|
| LocalView | 209,859 |
| Meeting title | 76,816 |
| Open Publica | 39,699 |
| Our analysed meetings | 1,973 |
| YouTube catalog | 243 |
| None (body type null) | 13,296 |

By type: council 182,871; planning and zoning 44,916; other board or commission 35,620; committee 24,273; county
commission or board 21,912; school board 13,495; parks and recreation 4,168; board of health 1,054; housing authority 281.
A random 25 of the title-based types were all right on a hand check.

## On the site (#2823)

A place's recorded meetings are listed by the search page's Meetings tab, scoped to a state and city. Once a city is
chosen, the Filters panel shows a **Body** select, after State. It lists the bodies that held meetings in that place
(from `GET /api/meetings/bodies`), plus "All bodies".

- Choosing one sets `?body=<body_type>`, sends `body_type` to `/api/search`, and goes back to page 1. The Meetings
  results and the tab count narrow together.
- The results line names the body ("Showing 1–20 of 71 Planning and zoning meetings · State: AL · City:
  Tuscaloosa"), and a removable "Held by" chip sits under the search box.
- Changing the state or city clears `body`. A `body` that isn't one of the place's bodies is dropped from the URL.
- Each meeting card shows its body label in small grey text.
- Each option shows its meeting count ("Planning and zoning (71)"). It is the count search gives for that body, so
  the results line agrees with the option once it is chosen (#2866).

### Counts match search (#2866)

`GET /api/meetings/bodies` used to count every recorded meeting in `meeting_body_type` whose jurisdiction name
contained the city. Search lists fewer: only analysed meetings (`event_meeting`) and transcript videos
(`event_documents`) that aren't analysed yet, matched to the place by exact jurisdiction or city name. On Tuscaloosa,
AL (local, 2026-12-09) "Other board or commission" read 17 against search's 1, so the options carried no counts.

Now the endpoint counts the same meetings as search's meeting count (`count_events` in `api/routes/search.py`): the
two legs, the same state and exact-name city match, and the same dedup (a transcript of an analysed meeting counts
once), each meeting's body looked up in `meeting_body_type` by `video_id`. A body none of whose meetings search can list
is left out. `meetings_total` is every such meeting for the place, with or without a body; `jurisdiction_id` keeps
only meetings whose body row names that jurisdiction. The response shape didn't change. The db test
`tests/db/test_meeting_bodies_match_search_2866.py` runs both queries on synthetic meetings and checks each body's count
equals search's.

## Not here

- `recorded_meeting_year` still has its own copy of the meeting catalog; moving it onto `int_recorded_meeting` is a
  follow-up.
