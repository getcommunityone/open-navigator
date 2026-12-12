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
