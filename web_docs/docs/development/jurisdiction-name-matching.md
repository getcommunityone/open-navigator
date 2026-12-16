---
title: Matching meeting names to places
description: How topic places and data center speaker counts choose the same government.
---

When two governments in a state have the same name, the meeting count and the speaker count need to
land on the same government. Otherwise the map can lose the speakers when it joins the two by ID.
`GET /api/topics/{topic_id}/places` and the `by_place` rows of `GET /api/data-centers/positions`
share `jurisdiction_match_ctes` in `api/routes/jurisdiction_match.py`
([#2403](https://github.com/getcommunityone/open-navigator/issues/2403)).

The match ignores case and common prefixes and suffixes such as “City of” and “town”. It considers
only governments in the requested state that the map can draw: a county with a geographic ID or a
place with coordinates. It prefers a government already in `topic_place_meeting` for the topic and
state, then an exact name, then the government type, then the larger population, then the lower ID.
If the serving database lacks `topic_place_meeting`, both endpoints skip that first preference.

The tie-break chooses an ID, not a count. Proposition readings still supply the v4 stances.
The positions endpoint still counts speakers from the analysed meetings or the caption fallback.

## Which government a decision belongs to

Each AI-extracted decision in `item_interestingness` carries the `jurisdiction_id` of the government whose meeting
it came from. It used to be found only by matching the decision's free-text `jurisdiction_name` against
`jurisdictions`. That name is usually blank, so 62% of decisions had no government and dropped off place pages, maps
and `topic_money_and_talk` ([#3472](https://github.com/getcommunityone/open-navigator/issues/3472)).

`int_civic__decision_place` now takes the government from the meeting first. The new column
`item_interestingness.jurisdiction_source` records which step supplied it:

1. `meeting_video`: the government the meeting's recording is attached to (`meeting_video_jurisdiction`).
2. `meeting`: `event_meeting.jurisdiction`, when it is a valid `jurisdictions` id.
3. `name_match`: the meeting's and decision's free-text labels, either a geoid suffix (`municipality_0177256`) or
   a place name (`City of Vader, Washington`, `Platteville, WI`, `sherborn_ma`,
   `Dover-Sherborn Regional School District`).

The most specific government wins. Towns, townships and school districts are never rolled up to a county (owner,
2026-12-13):

- If the two meeting sources disagree, and one is a county while the other is a city, town or school district inside
  it (per `jurisdiction_county_crosswalk`), the place wins. A shared name counts only when the crosswalk has no county
  for the place.
- The exception: if the body that met names a county (for example "St. Clair County Board of Commissioners", filed
  under St. Clair city), the county is kept and the meeting is listed for review.
- A census place that a town governs (the Dover CDP inside the town of Dover, MA) becomes that town.
- If the meeting resolves to a county but its own record names a single place inside that county ("City of Brockton,
  Massachusetts" on a school committee meeting whose video names Plymouth County), the place wins.
- A name match never lands on a county unless the label says county. A label that fits several governments is left
  unmatched.
- A label naming another state than the meeting's ("City of Dover, New Hampshire" on an MA meeting) is never
  name-matched.

Whatever is still unresolved or disputed goes on `gold.decision_place_review`, one row per meeting, with a `reason`:
`state_conflict`, `meeting_video_disagree`, `ambiguous_name` or `unmatched`. The dbt test
`assert_item_interestingness_jurisdiction_unmatched_share` fails if more than 5% of decisions have no government.
On the local warehouse (2026-12-13) that share fell from 62% to 1.05% (132 of 12,532 decisions).

A district that is only in the NCES LEA directory is still a government. The unified
school-district gazetteer has no Dover-Sherborn row. The directory does: LEA `2504290`,
name Dover-Sherborn, Massachusetts. `nces_school_district_gap` adds that row.
`jurisdictions.name` stays the directory name. The display name is Dover-Sherborn
Regional School District, which is what the district's meetings call it.
`jurisdiction_label_alias` matches the meeting labels whose key is not the directory
name: the regional-school-district form, the Sherburne misspelling, and the label that
names Dover, Sherborn, and the regional district together. That last one is attached
to the regional district, the government that had no row.

Meetings with a blank place label stay on `decision_place_review` as `unmatched`. On
the local warehouse (2026-12-15) that was 18 Massachusetts meetings and 41 decisions.
Their channel is DoverSherborn Cable, which carries Dover, Sherborn, and the regional
district, and `bronze_meeting_lookup_meeting` has no row for those videos. The place
rule does not read the body title.

Meeting labels use their own cleaner, `meeting_jurisdiction_label_key`. The shared
`normalize_jurisdiction_label_for_match` writes its patterns with doubled backslashes, which Postgres reads as a
literal backslash, so its "City of" and trailing "city / town / county" rules never fire. Fixing it would move the
matches of the other models that use it, so it is tracked separately in [#3504](https://github.com/getcommunityone/open-navigator/issues/3504).
