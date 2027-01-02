---
sidebar_position: 62
title: Data center meeting lean
description: How the story maps read the public's and officials' lean on data centers from Jev's screen of each meeting, the thresholds, the hand checks, the no-item exclusion, officials' action, related bills and the limits (#1113, #1117, #1136).
---

# Data center meeting lean (AI reading)

:::warning Changed 2026-12-10 (#3043)
`llm.typesafe.screen_transcripts` and `llm.openpublica.jev_screen` no longer ask `dc_public_lean`; new rows have it NULL and `QUESTION_VERSION` is unchanged. Jev reads captions with no speaker names, so it can't tell a resident from an official. See [Jev: what it is trusted for](./jev-what-it-is-trusted-for.md). Readings already stored stay in bronze; whether they're served is [#3044](https://github.com/getcommunityone/open-navigator/issues/3044).
:::

Counted speaker stance (`data_center_meeting_position`) covers only a few states. To show more of the country, the data
center story maps also show **Jev's reading** of each meeting where a data center came up
([#1113](https://github.com/getcommunityone/open-navigator/issues/1113),
[#1117](https://github.com/getcommunityone/open-navigator/issues/1117)). Jev is a cheap yes/no and multiple-choice
transcript classifier (`packages/llm/src/llm/typesafe/screen_transcripts.py`). It returns probabilities, never text, so
every value here is an AI reading of a transcript, not a count of speakers. The maps label it that way.

## The questions

Jev answers these per meeting (`bronze.bronze_transcript_screen_jev`):

| Column | Question, in short | Answers |
|---|---|---|
| `dc_public_lean` | How did **members of the public** lean on a large data center facility? Officials, staff, consultants and the applicant don't count; IT equipment or a records "data center" doesn't count. | `mostly_opposed`, `mostly_supported`, `mixed`, `no_public_comment_on_data_center` |
| `dc_official_lean` | How did **elected officials** lean? | `mostly_supportive`, `mostly_opposed`, `divided`, `no_official_position` |
| `dc_outcome` | What happened to the data center item? | `approved`, `denied`, `moratorium`, `tabled_or_deferred`, `discussed_no_action`, `no_data_center_item` |
| `dc_project_approved_p` | P(the approved item was a specific data center project, not rules limiting data centers) | 0–1 |

Only rows under the **current question version** are used: the version with the latest `screened_at`
(`stg_jev__transcript_screen.is_current_question_version`). It isn't hardcoded, so a reworded question takes over as
soon as its first rows land; older versions asked differently worded questions and aren't mixed in.

## The two readings shown

`data_center_meeting_lean` (gold, published to `public`; PK `video_id`, FK `jurisdiction_id` → `jurisdictions`) has one
row per meeting video in `data_center_meeting_mention` with a current screen, and two flags:

- **`public_against`**: `public_lean = 'mostly_opposed'` with probability ≥ 0.7.
- **`officials_sided_against_public`**: the public mostly opposed **and** officials mostly supportive **and** the outcome
  is not `moratorium` or `denied` **and** it isn't approving rules (`dc_outcome = 'approved'` with
  `project_approved_p` < 0.3 doesn't count).

The API sums them per state (positions `by_state`, national, never narrowed by the scope) and per government
(meeting-mentions `by_place`) as `public_against_meetings` and `disagreement_meetings`. If the table is missing the
counts are 0 and nothing fails.

On the maps, an area with **no counted speakers** and at least one public-against meeting is a lighter tint of the
Spoke against red; disagreement meetings are not drawn on the map (no outlines, at the owner's request) but are stated in the hover card, readout and data table. Counted speakers always win the fill.

## Meetings with no data center item, and what officials did (#1136)

Most meetings used to be grey "no position": the public didn't comment on a data center. #1136 adds two columns to
`data_center_meeting_lean`:

- **`excluded_no_item`**: Jev's `dc_outcome` is `no_data_center_item` (the keyword hit was IT equipment, a records
  "data center", a passing remark), the meeting has no served reading (`public_against` and
  `officials_sided_against_public` both false), **and** the screen read the whole meeting: every chunk of the
  transcript (`chunks_screened` ≥ `chunk_count` in `stg_jev__transcript_screen`, #2987), or every matched passage
  (`passages_covered`, if the passage-aware re-screen of #1145 ever adds it). Such meetings leave the data center maps,
  the meeting list, the counts and the hero totals. A partial read still never excludes: #1145 found the screen once
  read only the first chunk or so of long transcripts, and Albuquerque City Council (2026-11-02) scored
  `no_data_center_item` from one chunk while a resident condemned "AI data centers" at 1:22:10. Until 9 Dec 2026 the
  flag waited on `passages_covered` and was false for every row; #2987 found that every "no item" reading then on
  file had read the whole transcript, so it switched the flag on for whole reads.
- **`official_action`**: where the public didn't comment (`public_lean = 'no_public_comment_on_data_center'`), what
  officials did with the item:
  - `for`: approved, and Jev read it as a specific project (`project_approved_p` ≥ 0.3, the same cut as the
    disagreement rule; approving rules that limit data centers is not "for the project");
  - `against`: a moratorium, a denial, or tabled/deferred (against or paused);
  - `none`: discussed with no action, approved rules, no item, or the public commented (the public reading governs).

The API counts them as `official_action_for_meetings` and `official_action_against_meetings` per state (positions
`by_state`, and meeting-mentions `by_state` filtered by `site_id` / `strength` and the counted meetings, #1603, #5136), per
government (meeting-mentions `by_place`) and nationally (`lean_totals`, `scope_lean_totals`, with
`excluded_no_item_meetings`). `StoryStatesMap` prefers meeting-mentions `by_state` when it carries those fields so
officials'-action bands always match the active filter. They are named apart from `official_for_meetings` / `official_against_meetings`, which
#1549 already serves per government from the officials' **lean** (`official_lean`, how officials spoke), not from what
they did. The counts read the columns through `to_jsonb(l) ->> '…'` (the #1207 rule), so a serving copy built before
this change counts 0 instead of failing. The meeting-mentions list, its counts and the maps
hold only the meetings in `topic_meeting` that have a state, so the Data Centers page shows the same number as the topic
map and the captions (#5136): 9,590 for the nation on 2026-12-23. A database without `topic_meeting` leaves out only
`excluded_no_item` meetings, when its mart has the column.

On the home states map (data centers only), a state with no counted speakers and no public-against reading is banded
by what officials did, in proportion to its real meetings: a lighter tint of Spoke against (denied, paused or tabled),
then a lighter tint of Spoke for (approved a project), and the rest grey. The legend keeps its four colours (#1111);
the two tints are explained in a note under the map (no "(AI reading)" in visible labels, #1277: the method note names
the classifier), named in the hover line, and listed in the data table. The state's county map keeps the #1549 colour
for counties whose only reading is the officials' own.

### Counts after #2987 (local warehouse, 2026-12-09)

| | Before | After |
|---|---|---|
| Data center meetings with a reading, national (all states) | 2,863 | 2,225 kept, 638 no item (whole transcript read) |
| Alabama | 146 | 112 kept, 34 no item; 57 of the 112 have a public or officials' side |

### Counts (local warehouse, 2026-11-26)

| | Before | After |
|---|---|---|
| Meetings on the data center maps, national | 1,831 | 1,831 (0 dropped until #1145; 617 would qualify as no item on today's partial read) |
| Officials acted for / against or paused, national | not shown | 36 / 64 |
| Meetings without a public or officials' reading (grey), national | 1,552 | 1,452 |
| Meetings, Alabama | 71 | 71 (11 would qualify as no item) |
| Officials acted for / against or paused, Alabama | not shown | 6 / 11 |
| Grey, Alabama | 65 | 48 |

Only 36 of 170 no-comment approvals count as "for": Jev read the other 134 as approving rules, not a project.

### The meeting's own line on its card

Each meeting-mentions item carries `ai_official_action` (`for`, `against` or null). Where the public didn't comment,
the card's stance line says what officials did: "No public stance; officials approved the project" or "No public
stance; officials denied, paused or tabled it". Discussed with no action keeps "Mentions data centers; no public stance
in this meeting".

### Hand check of no-item meetings

22 meetings with `dc_outcome = no_data_center_item`, sampled at random (12 with P ≥ 0.7, 10 below), read against
their transcript passages:

- 20 had no data center item: IT server rooms (Calaveras County, Pacifica, Ceres, Woodford County schools), records
  or research "data centers" (Everett schools' Education Research and Data Center, Douglas County's juvenile data
  center, Little Rock schools), passing remarks (Brook Park on Facebook's Ohio campus, Madison Heights, Saginaw,
  Forest Lake, North Reading, Boston, Armada, Monte Vista, Federal Way, Snoqualmie, Marion County schools).
- 2 were misses: Chandler, AZ (2026-05-21, P 0.70), where residents asked about AWS data centers in public comment,
  and Philadelphia (2026-04-15, P 0.51), a council discussion of data center demand on the grid. Neither had a vote.
  Brisbane, CA (zoning classifications for data centers, P 0.62) is borderline and counted as right (no item).

So about 9 in 10 of the passages read look like no item, whatever the confidence, but the check read only the
matched passages shown here, and the screen itself read only part of each transcript (#1145). The exclusion therefore
waits for full passage coverage rather than a probability cut.

## Related state bills (#1136)

Each meeting-mentions item carries `related_bills` (`api/routes/topic_related_bills.py`): state bills on data
centers from `topic_legislation_bill` (#1130; data centers are topic 100001), in the meeting's state, where the
meeting falls between a year before the bill was introduced and a year after its last action. Up to three, closest in
time first, each with `category` (`restrict` for a ban, moratorium or restriction; `incentive`; `protect`; other
categories such as `study` are not shown), `status`, `url` and `aligns_with_title` (under a title that says residents spoke
against data centers, a restricting bill agrees with it and an incentive doesn't). The full card lists them as links; the
compact map hover card names the closest one as plain text, with "N more". When the table isn't in the database the
list is empty. Ballot measures are not shown: `event_ballot_measure` isn't built yet.

In the local warehouse (2026-11-30), every one of Alabama's 40 newest meeting passages has a related bill (for
example SB 270, on Public Service Commission review of large-load data center contracts, `restrict`, passed one
chamber).

## Hand checks (#1113)

- First run (1,830 meetings, about $1.76): of 8 sampled "opposed", 6 right, 1 ambiguous, 1 wrong (a juvenile records
  "data center"). "Supported" was 3 of 7 right and "mixed" 1 of 5; confidence (0.82–0.98) didn't separate the wrong ones.
- Second run, questions split into public and officials and limited to large facilities (1,829 meetings, $1.85): 32
  states had a public-opposed meeting at p ≥ 0.7. "Supported" and "mixed" stayed weak (about 2 of 4 right).
- Disagreement defined as public opposed and (officials supportive or outcome approved) gave 44 meetings; a check of 10
  found about 5 plausible, 4 false and 1 unclear. The false ones approved rules or a moratorium, which is why the rule
  now needs officials supportive, excludes moratoriums and denials, and asks Jev whether an approval was a specific
  project (`dc_project_approved_p`, filled by the third re-screen).

So only "public mostly opposed" (about 7 of 8 right) and the refined disagreement rule are shown.

## Decision: the headline gates on confident "against" only (#1134)

**Replaced on 17 Dec 2026** by [#4419](https://github.com/getcommunityone/open-navigator/issues/4419) and
[#4493](https://github.com/getcommunityone/open-navigator/issues/4493): no title says "hates" or "loves", and a lean title
speaks only for the meetings we have read (gates in [Story captions](story-captions.md)). The record below is kept as it
was decided.

The data-center story's **America hates data centers.** used to rest only on 29 hand-counted speakers in 4 states. It
may now also pass on this reading: confident (p ≥ 0.7) "public mostly opposed" meetings of at least **50 nationally,
10 for a state and 3 for a city or other single place** (a single government holds few data center meetings, so 3
separate meetings is the least that is more than one evening's crowd). Because "supported" and "mixed" failed the hand
checks above, the gate does **not** compare against them (no "against ≥ 2× for/mixed" ratio), and the sentence states
only the against count: "The public mostly opposed data centers in 283 meetings across 32 states (AI reading of
meetings)." (worded "mostly opposed", not "leaned against", since #1190) The confident for, mixed and spoke counts are served on positions `lean_totals` / `scope_lean_totals`
(`public_for_meetings`, `public_mixed_meetings`, `public_spoke_meetings`, same p ≥ 0.7) for audit only. On 26 Nov 2026
they were 14, 7 and 304 nationally; the 1,449 confident "no public comment" meetings are not counted as spoke.

## Decision: one title from the caption picker (#1134, #1125)

The title for every view of the story (home hero, story header, Overview) comes from one function, `pickCaption`
(`web_app/src/utils/storyCaption.ts`; thresholds in [Story captions](story-captions.md)). Until 17 Dec 2026 (#4419): "hates" first (the gates
above, or the speaker gate), then "is divided on" (officials sided against the public in at least 10 meetings, or counted
speakers split with both sides substantial), then volume and the question. A place gets exactly one title. "Divided" and
"hates" never rest on the "supported" or "mixed" readings. On 26 Nov 2026 no Alabama scope reached a conclusion: the
state had 6 confident public-against meetings (under 10) and no officials-sided meeting, and Tuscaloosa had none.

## One map layer at a time (#2212, #2233)

Few meetings carry a public side, so in most states the county map had little colour (Alabama: the public took a side in
about 9 of 86 meetings). A topic map now shows **one layer only** (owner, December 6, 2026; AGENTS.md "UX: simple
first"):

- **Comments:** states or counties coloured for or against, where some area has a side.
- **Data center locations:** on the data-centers topic only. Every site in `public.data_center_site` with coordinates
  and a live status is drawn as a diamond: filled dark = operating, grey = under construction, outlined = planned. The
  sites come from the US Data Center Registry, with base data from Compute Atlas, and from Epoch AI, all CC BY 4.0.
  The map reads them from `GET /api/data-centers/site-points?state=`, which returns only what a marker needs and has no
  limit, so the national map draws about 2,100 sites.
- **Cities:** the city, town and school-district rings, over plain counties.

How the map chooses:

- It opens on Comments where any area is coloured for or against. Otherwise it opens on Data center locations
  (data-centers topic) or Cities (other topics), and one line says why: "No public comments took a side here yet, so
  the map shows …".
- On data-centers maps, both state and national, a pill toggle lets the reader choose (#2245). It has a speech-bubble
  icon for **Comments** and a map-pin icon for **Data center locations**, and the selected side is filled in the Data explorer's slate green (`#354F52`, #2255).
  Comments is greyed out where no comment took a side.
- On the national map, the sites layer is drawn like the Data explorer's **Bubbles** view (#2253): each state is a plain
  light shape (the comment map's box grid is not drawn, because its grey boxes read as a hatch), and each state with at
  least one mapped site gets one teal circle near its centre, area scaled by its count, with the count in white. Hovering
  a circle gives the state's split by status. States with no mapped site get no circle, and sites the inventory gives no
  state for are left out (`stateSiteBubbles` in `siteMarkers.ts`). Hover and click on a state work as on the comment map.
- On a state, the sites layer is a street map (#2279, `SiteStreetMap`; its old frame `SiteLayerFrame` was removed in #2855), drilled in place like the
  Data explorer's place map: sites close together are one round slate-green numbered bubble that splits as you zoom (clicking it
  zooms in), and each site is a round pin coloured by status, down to street level. A pin's popup gives the site's name,
  operator, status, city and street address when the inventory has one, and a link to its source page. The open pin is
  kept in the URL as `?site=<data_center_site_id>`, so Back, reload and a shared link land on it. Clicking the map never
  leaves the page; the story's own drill-down stays a link. The map opens fitted to the state and can't be zoomed out
  more than one step past that, nor panned past the country.
- The choice is kept in the URL as `?layer=comments|sites|cities`.
- The key, the caption and the hint describe only the layer shown. The Compare menu appears only on the Comments
  layer.
- Plain layers draw the states or counties in one neutral colour: no grey shading by meetings.
- The national map for other topics is unchanged.

Code: `web_app/src/components/stance/mapLayer.ts` (the choice), `LayerSwitch.tsx`, `siteMarkers.ts`, `StoryCountyMap.tsx`
and `StoryStatesMap.tsx`; API `api/routes/data_center_site_points.py`.

## The map drills on its own; the story is a link (#2304)

Owner, 2026-12-07: the map should drill down like the Data explorer map, on the same page, and should not open the story.

- Clicking a state on a national story map (the home cards and the story Overview) zooms the map into that state and
  shows its counties in place. The story keeps the place it speaks for.
- The map's own state is in the URL as `map_state` (`utils/mapDrill.ts`, `hooks/useMapDrill.ts`), apart from the story's
  `state` and `city`. It is a history push, so Back steps the map back out.
- Over a drilled map, `MapDrillBar` shows "United States › Alabama" and a plain link, "Read Alabama's story →". That
  link is the only way from the map into a place's story. On a meetings-only topic, the link opens the state's meetings.
- On the home cards, clicking a county shows what was said there; it no longer opens the story. On the story page, the
  county's list of towns still narrows the story, because it is an explicit list.
- #2332 (owner, 2026-12-07, on #1252: "should not drill down to story at all from map"): the topic story pages
  (`pages/TopicStory.tsx`, every topic but data centers) drill the same way, and a click on a town's ring opens its
  county's list instead of narrowing the story. Choosing a state in a county map's picker moves the map, not the story.
  "United States" on a state story still widens the story, as on the home cards, because the map has no other way out.
- #2337: any change of place or level clears `map_state`, so the map follows the place chosen. That covers a pick in the
  header or the home title, National (header, phone toggle, home level), a story's place control and `/stories`.
  `utils/headerPlace.ts` (`searchAfterPick`, `searchForNational`, `searchForScope`), `HomeV9` `setUrlNational`, and
  `applyPlace` in `DataStories`, `DataStory` and `TopicStory`.
- When the story already speaks for the state, there is no bar and no story link: the reader is already in that story.

## Open Publica as a second source (#2904)

The data center marts read two sources, not one. `data_center_meeting_mention` holds YouTube transcripts
(`source = 'youtube'`) and Open Publica transcripts (`source = 'openpublica'`, from
`bronze.bronze_openpublica_transcript`, with place, date and title from `meeting_openpublica`). Open Publica rows
carry `meeting_id`, and their `video_id` is `'openpublica:' || meeting_id`, so every reader that counts distinct
`video_id` (the home card's Meetings, the county map, the lean joins) counts them without a change. The key of an Open
Publica passage is `md5('openpublica|' || meeting_id || '|' || passage_index)`; YouTube keys keep their old hash.

**A meeting on both counts once.** An Open Publica meeting whose `video_id` is a YouTube recording we already read
(`int_data_center_transcript__passage`) is left out of the Open Publica rows, so it shows as its YouTube reading.

**Votes.** `topic_decision` (topic 100001) and `data_center_meeting_position` also hold Open Publica rows (`event_meeting_id`
null): a recorded vote counts when its own wording says a data center word, or a public comment that does is linked to
it (`int_data_center_openpublica__vote`). The Votes tile sums the tallies that record both a yes and a no count.

**Public comments.** An Open Publica meeting has no Jev screen, so `data_center_meeting_lean` reads its sided public
comments (`openpublica_meeting_comment`: the side comes from the wording rule or Jev, #2779) that say a data center
word, officials left out (`is_official`). `public_lean` is the side with more comments (`mixed` on a tie) and
`public_lean_p` is that side's share, so the same 0.7 rule as Jev's applies. `reading_source` says which reading a row
is (`jev` or `openpublica_comments`); a meeting Jev screened keeps Jev's. A meeting with no sided comment has no
reading rather than a "silent" one. Speaker names are never in these marts; where the position mart counts people,
they are the "First L." names Open Publica's comments are served with.

**Shares.** `recorded_meeting_year` already counts Open Publica transcripts (#2596), so a data center share of
recorded meetings has them in the numerator and the denominator alike.

## LocalView recordings (#2931)

LocalView's YouTube recordings aren't in our own YouTube catalog (`bronze_event_youtube`), so until December 2026 the
data center list had no place for them and left them out, though recorded meetings counted them. They now take their
place, date and title from `int_recorded_meeting__placed`, the same rules the recorded-meeting count uses. They are
`source = 'youtube'` rows.

The two hold-out lists (`int_school_board_recording`, `int_not_a_meeting_recording`) used to check only our YouTube catalog
and Open Publica. They now also check recordings outside the catalog (`int_uncatalogued_recording`: LocalView and vendors
such as Granicus), so school boards, recaps, ceremonies and concerts from those sources stay out here and in every other
table that reads the lists. Gated channels stay out too.

- Measured on 2026-12-21, this adds 1,645 LocalView meetings.
- Some LocalView meetings carry only a county, so a town's meeting can show under its county (Mount Airy, Maryland under
  Carroll County). Recorded meetings already count them that way.
- The test `assert_data_center_mentions_include_localview_2931` fails when one is missing (a duplicate recording already
  listed under its twin in `int_meeting_copy__youtube_direct` counts as covered, #3010, #5369), and
  `assert_data_center_mentions_no_school_board_title_2931` fails when a school board's meeting is on the list.

## Recaps, highlights and news are not meetings (#3009)

A recap show, a highlights reel, a news conference, a ceremony, a "State of the City" speech, an episode of a mayor's
programme or a local news programme is not a meeting of a public body, so it is not counted as one. One dbt model,
`int_not_a_meeting_recording` (one row per `video_id`, primary key `video_id`), holds the rule, and
`data_center_meeting_mention`, `data_center_meeting_lean` (through the mentions), `data_center_meeting_position`,
`data_center_comment`, `data_center_openpublica_comment` and `meeting_comment` read it. It reads the meeting screen
kind (`stg_jev__video_meeting_kind`) and the title, not `meeting_video_kind`, which is downstream of the data center
marts. `matched_by` says why:

- `not_government`: the screen says the video is not government and the title has no meeting, session or workshop word.
- `title`: the screen says `government_other` and the title says recap, highlights, news or press conference, ceremony,
  flag raising, state of the city / county / community, mayor's minutes / take, episode or key moments.
- `other_no_body`: the screen says `government_other` and the title names no body or meeting.
- `recap_title`: the title is a recap of a meeting, whatever the screen said.
- `event_title` ([#4565](https://github.com/getcommunityone/open-navigator/issues/4565)): the title names a school or
  community event (a concert, recital, choir, band or music assembly, a graduation, ceremony, parade, banquet, awards,
  celebration, tree lighting, students or graders) and no meeting word (meeting, council, commission, board, committee,
  session, hearing, workshop, trustees, selectboard, aldermen, supervisors, legislature, agenda, budget, planning,
  zoning, town hall, forum, caucus), whatever the screen said. The two word lists are the dbt macros
  `event_title_regex` and `event_title_meeting_word_regex`. On December 18, 2026 it caught 3,607 of 292,309 videos,
  almost all school assemblies, graduations, awards and ceremonies.

`recent_transcribed_meeting` (the homepage's recent meetings) reads the model too, since #4565: see
[What's New recent meetings](./whats-new-recent-meetings.md).

The singular test `assert_not_a_meeting_recording_held_out_of_data_center` holds the 14 Alabama recordings in the issue,
and every row of the model, out of the served tables. Titles with a meeting word ("Council Meeting", "Work Session")
are never caught by the screen rules.

## Limits

- It is a classifier's reading of a transcript. A meeting can be misread; the hover line says "AI reading" and the
  legend says "AI reading of meetings".
- "Supported" and "mixed" public leans are kept in the mart for audit but never served on a map, so the maps can only
  show opposition, never support, from this source. Support shows only where speakers are counted.
- Coverage follows the screen: while a re-screen under a new question version is running, only the meetings already
  screened under it count, so the numbers grow as it finishes.
- A meeting is placed by its government; a meeting whose government isn't in `jurisdictions` counts for its state but
  isn't on the county map.
- Only meetings in a US state are read
  ([#1772](https://github.com/getcommunityone/open-navigator/issues/1772)). A recording with no state, such as a
  Canadian council or a CBC news broadcast that mentioned a data centre, is on no state's map, so it is left out of the
  nation's counts too. The nation's count is always the sum of the states' counts. On December 4, 2026 this left out
  28 recordings, one of which (`yAHKSkw-VC4`, a CBC Saskatchewan newscast) had made the nation's count of meetings
  where officials sided against the public one more than the states' sum (23 against 22).
- Officials' action is an AI reading of the outcome, not a recorded vote. "Tabled" is grouped with "against" as
  "against or paused"; a tabled item may come back.

**The home topic map follows the rule too (#2997).** The home page's data center map counts meetings from
`topic_meeting_year`, which now leaves out `excluded_no_item` meetings as well. Alabama, 9 Dec 2026: 140 → 107 meetings.
