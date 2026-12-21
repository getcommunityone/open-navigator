---
sidebar_position: 63
title: Story captions
description: How each topic story and Browse topics tile picks the strongest true statement for its place, the thresholds behind each rule, and why (#1125).
---

# Story captions

[#1125](https://github.com/getcommunityone/open-navigator/issues/1125). The owner (26 Nov 2026) asked for a compelling
caption for every topic: lead with disagreement where it is high-volume, and otherwise with high volume where states
differ. Only the data-center story had a conclusion ("America hates data centers."); the rest said "X talked about Y in N
meetings." or showed a fixed blurb.

## Decision (6 Dec 2026, #1165): one hand-count sentence

[#1165](https://github.com/getcommunityone/open-navigator/issues/1165). "N speakers counted by hand in K states: A against
and B for." is built in one place, `handCountSentence(speakers, where)` in `web_app/src/utils/clauses.ts`. The caption basis
(`storyCaption.ts`) and the hero points (`heroPoints.ts`) call it; the old copies `speakerBasis` and `handCountLine` are
gone. It returns null for no speakers, so no zero is ever stated. The "hates" meeting gate is `HATES_MIN_MEETINGS` alone
(`storyConclusion` and its `minLeanMeetings` were already removed), and the dead `'scope'` screen kind is gone (the
`?screen=scope` alias to the Overview stays for old links).

## Decision (6 Dec 2026, #2085): `side=all` captions name both the public and officials

[#2085](https://github.com/getcommunityone/open-navigator/issues/2085). Under Compare **All comments** (`side=all` on v4
proposition topics), `GET /api/topics/{topic}/caption-facts?side=all` folds voting officials' readings into the
`public_*` meeting counts. Calling those combined counts meetings "where the public spoke" broke the site-wide scope
label rule (`web_app/CLAUDE.md`): for homelessness `p4-clear-encampment`, `side=all` counted 343 meetings (172 for, 138
against, 33 split) when the public alone took a side in only 245.

- When `facts.side === 'all'` on a v4 reading (`isAllSides(facts)` in `storyCaption.ts`), the caption basis, subhead,
  fallback, and `TopicStory` positions screen name both groups ("where the public or officials took a side", "neither
  took a side", "How the public and officials leaned").
- `side=public` and v1 topics (which ignore `side` and always return public-only counts) are unchanged.

## Decision (12 Dec 2026, #2135): a "divided" title names who is divided

A bare "[Place] is divided on [topic]." left the reader guessing who disagrees with whom (the subtitle could say the public
was against in 146 of 162 meetings). Every "divided" title now names the groups, built on the Compare `Who` model
(`Who` / `whoOf` in `storyCaption.ts`, #2158):

| Case | Title |
|---|---|
| Officials sided against the public at volume (rule b) | "[Place]'s public and officials are divided on [topic]." |
| The public's side is the opposite of the recorded votes (#1781) | "[Place]'s public and its recorded votes are divided on [topic]." (Compare: All "public, officials and recorded votes"; Officials "officials and their recorded votes") |
| The public splits within itself (counted speakers, or the positions split verdict) | "The public in [Place] is divided on [topic]." (All: "The public and officials in [Place] are divided ..."; Officials: "Officials in [Place] are divided ...") |

For the nation [Place] reads "America". "[Place]'s" folds the possessive into the place control (#2240), so the blank still
works. A one-sided title (rules p, a, p2, a2) says whose view it is when Compare is not the public: "The public and
officials in [Place] mostly oppose [topic]." (All), "Officials in [Place] ..." (Officials). The public is the default, so its
titles stay "[Place] mostly opposes [topic]." and the ⓘ under the title names the public. The "How we counted" strong-verb note
says the same: where more recorded decisions went the other way, the title names who disagrees.

## Decision (6 Dec 2026, #2103): `side=council` captions, hero points and the strong-verb note name voting officials

[#2103](https://github.com/getcommunityone/open-navigator/issues/2103). Under `side=council` the API fills `public_*` with
the voting officials' readings, so the captions stopped saying "the public". `whoOf(facts)` in `storyCaption.ts` gives
`'public' | 'all' | 'council'` (council only on a v4 reading), and one table of words (`WHO`) feeds the basis, the
subhead, the fallback line and `strongVerbNote(topicKey, who)`.

- `council`: "138 of 245 where voting officials took a side", "In 8,336 no voting official took a side", "How voting
  officials leaned on ...". Captions carry `council: true` (as `allSides: true` for `all`).
- The story's own "fever pitch" subhead (written about public comment) is used only on the public side.
- `heroPoints` point 1 reads "where the public mostly opposed", "where the public or officials mostly opposed" or "where
  voting officials mostly opposed" from `HeroRead.who`; `DataStory` sets it from the caption facts.
- Not yet changed: the `TopicStory` positions screen and `TopicPositionsBreakdown` still use the `allSides` boolean, so
  they say "the public" under `council`.

## Decision (4 Dec 2026, #1774): a screen's headline says what there is first

[#1774](https://github.com/getcommunityone/open-navigator/issues/1774). The owner, on the Alabama story's Agendas screen:
"This is very hard to read and understand". The headline read "None of the 1 meeting agenda that names a data center in
Alabama is for an upcoming meeting." It opened with a negative, counted one thing as "the 1" and kept its point for the
last words. Four sentences had that form. Each now says what there is, then what is missing, and reads right for one and
for many. A headline still never starts with a figure, so the place comes first, and no sentence states a count of 0.

| Screen | Before | Now |
|---|---|---|
| Agendas, none upcoming, one agenda | None of the 1 meeting agenda that names a data center in Alabama is for an upcoming meeting. | In Alabama, 1 meeting agenda names a data center. Its meeting date has passed. |
| Agendas, none upcoming, many | None of the 12 meeting agendas that name a data center in Alabama is for an upcoming meeting. | In Alabama, 12 meeting agendas name a data center. All are for meetings whose date has passed. |
| Agendas, some upcoming | Of 12 meeting agendas that name a data center in Alabama, 3 are for upcoming meetings and 9 for past ones. | In Alabama, 12 meeting agendas name a data center: 3 for upcoming meetings, 9 for past ones. |
| Sites, none operating | None of the 3 data center sites in Alabama are listed as operating; 2 are planned or under construction. | In Alabama, 3 data center sites are listed: none as operating yet, 2 as planned or under construction. |
| Who spoke, no speaker | None of the 9 meetings reviewed in Alabama had a public speaker on a data center item. | The 9 meetings reviewed in Alabama had no public speaker on a data center item. |
| How readers answered, nobody chose it | None of the 50 readers across the country answered disagree so far. | No reader across the country has answered disagree so far (50 answers). |

The old Agendas and Sites sentences could also state a 0 ("and 0 for past ones", "0 are planned or under construction")
when one side was empty. The new forms leave the empty side out, and say that a past agenda's meeting date has passed,
not that the meeting was held (the record has the date, not whether it met): "In Alabama, 4 meeting agendas name a data center, all
for upcoming meetings." The forms are `agendasHeadline`, `sitesNoneOperatingHeadline` and `speakersNoneFound` in
`web_app/src/utils/dataStory.ts` and `noneChoseSentence` in `stanceContinuum.ts`, with tests in
`headlineForms.test.ts`.

## Decision (18 Dec 2026, #4566): plain, neutral words on the story, the rankings and the alerts

The release review of v1.0.0-rc.1 (18 Dec 2026) flagged loaded words and verdicts for whole places that #4419 left in the
lines under the headlines. Under the plain-words rule ([#4493](https://github.com/getcommunityone/open-navigator/issues/4493)):

- **Officials for, the public against.** The disagreement flag (`officials_sided_against_public`) is set where the public
  mostly opposed and officials mostly supported. Every line names that direction plainly, never "sided against the public"
  or "pushed back": "Across America, in 11 of 62 meetings where both took a side, officials were mostly for it and most
  public speakers against it." The (b) basis reads "In 23 meetings across 10 states, officials were mostly for data
  centers while most public speakers were against." Map keys, data tables and hover lines say "Officials for, most public
  speakers against" or "meetings where officials were for it and most public speakers against".
- **No verdict for a place.** The overview line counts speakers: "In Alabama, 11 of 12 speakers spoke against data
  centers." (was "Alabama pushed back"; also no "welcomed", "was divided", "was split"). The rankings gauge says "In all 23
  ranked places, most public speakers on data centers spoke against it (781 speakers in all)" (was "leaned against"); a
  place counts on a side only when its raw and its shrunk share agree. The home map's reads headline gives the base:
  "In the 38 meetings we read in Alabama, residents who spoke were divided on this question: ..." (was "Alabama was
  divided"), and past three states it names "4 states", never "the 4 states we read".
- **Both sides in hero point 1.** Point 1 is titled "Where residents took a side on data centers" and gives the for side
  from the same scope and set as the against figure: "171 meetings where the public spoke against data centers, and 9
  meetings where the public spoke for them." With 0 it says "none on record"; when the set has no for count the clause is
  left out. A place's hand count leads point 1 only from the story's speaker basis (10 speakers); below it the point is the
  national line, under "Across the U.S.".
- **Counts beside their unit.** The sides row under the map says "In 9 meetings we read. A person who spoke at two
  meetings counts twice." Votes read "16 for, 2 against", not "16–2". The dumbbell's change reads "up 5.1 points", not
  "+5.1 pp". The data centers page's concern line reads "In data center meetings on record nationally (May 2011 to May
  2026), traffic came up most, in 406 of 5,221 objections (8%)." (dates from `first_meeting_on` and `last_meeting_on` on
  `GET /api/data-centers/concerns`).
- **Plain control words.** The Compare checkbox reads "Leave no-side places grey" (was "Exclude neutral (no side)");
  "Not read yet" (was "Not yet analyzed"); the story's progress says "1 of 16" in both places (was "Fifteen to go" beside
  "1 of 16"). A narrow window with a mouse says "Tap or click a county", never "Hover" alone. The topic alert promise
  reads "you'll get an alert when an agenda in a place you follow lists data centers".
- **Phone fit.** A heading whose list is folded behind "More on this screen" goes with it, on a phone as on a desktop
  (#4503), so "Across the U.S." never stands alone.

Older decisions below keep their original wording as a record; where they quote "sided against the public" or "pushed
back", this decision replaces those words.

## Decision (17 Dec 2026, #4419): headlines speak for the meetings we have read, never for a place

The owner, after the release review of v1.0.0-rc.1 ([#4419](https://github.com/getcommunityone/open-navigator/issues/4419)):
drop "hates" and "loves". **This replaces the strong-verb decisions of #1711 and #4364 below.** A headline must not take a
side in the site's own voice, and it must not speak for a whole place.

- **No strong verbs, no "mostly".** `CaptionCopy.hates` and `loves`, `isStrongLean`, `hasStrongVerb` and `strongVerbNote`
  are gone. The note under the map that printed "[Place]" and "[topic]" is gone with them.
- **A lean title** reads `In most meetings we've read in [place], residents who spoke {predicate}.` The predicate comes
  from `TopicPositions.againstTitle` / `forTitle` in `topicPositions.ts`: past tense, no "mostly", with `{T}` where the topic
  control sits (`wanted limits on {T}`, `were against {T}`, `wanted {T} ended`). A topic with no words of its own reads
  `were against {T}` or `were for {T}`. Traffic safety reads `on {T} wanted traffic slowed`, never "wanted traffic safety".
- **The group is named.** Officials' readings say "officials who voted". The combined reading says "residents and officials
  who spoke".
- **A split title** reads "In meetings we've read in [place], residents who spoke were divided on [topic]." A chosen question
  keeps its own words (`on {T} were divided over plans to …`, #2133).
- **Two gates for a lean title.** `LEAN_MIN_READ_SHARE` = **0.5**: at least half of the scope's meetings on the topic have
  been read. `LEAN_MIN_SHARE` = **0.6**: the winning side is at least 60% of the meetings where residents spoke. A scope
  that lacks either count fails the gate. Nothing is guessed.
- **Why.** The meetings we have read are chosen by worth, not at random, so no share of them can speak for a place. "Mostly
  wants limits on short-term rentals" stood on 98 of 187 meetings (52%), with 12,468 of 14,186 meetings on the topic not
  read yet.
- **Below the gate** the title is "What residents said about [topic] in [place]." The basis keeps the real counts: "We've
  read 1,718 of 14,186 meetings on short-term rentals. Residents spoke on it in 187; in 98 of those, most wanted limits."
  No zero clauses.
- **A broader scope's title** (`wider_position`) follows the same voice and the same gates. Its meetings on the topic come
  from the state's row in the caption facts; a state with no row fails the gate and the place keeps its own title. The
  count-only rules (the old `sentiment` and `wider_sentiment`) have no share to test, so they take no side: the legacy
  `sentiment` title is the neutral one and `wider_sentiment` is gone.
- **Data-center points** (`heroPoints.ts`) are titled "Where residents spoke against data centers", "Where a data center was
  tabled, denied or paused" and "Where officials and speakers differed". A point uses the place's own figure only from
  `LEAN_MIN_MEETINGS` (5) meetings. Below that it shows the national line, marked "Nationally:".

The #1711 and #4364 sections that follow are history. The thresholds table lists the new constants.

## Decision (3 Dec 2026, #1711): "hates" and "loves" only for a strong lean (replaced by #4419)

The owner, answering the outside review in [#1689](https://github.com/getcommunityone/open-navigator/issues/1689):
keep "hates", but only for the more extreme cases, above a stated threshold, and treat "loves" the same way. The review's
example was "Texas hates data centers." on 17 of 18 meetings, shown beside "3 people spoke on it", while Mississippi read
only "talked about data centers in 7 meetings". The page never said what earned the verb.

- **The rule.** "hates" (or "loves") leads only when the public spoke in at least `STRONG_MIN_MEETINGS` = **20** meetings at
  that scope and at least `STRONG_MIN_SHARE` (70% then, **75%** since 17 Dec 2026, below) of those meetings leaned that way (against for "hates", for for
  "loves"). 14 of 20 passes; 13 of 20, and 19 of 19, do not. `isStrongLean` in `storyCaption.ts` tests it.
- **Below it** a majority reads "mostly opposes" / "mostly supports" (or the topic's own words), as the lower tier of
  #1224 already did. Texas (17 of 18) reads "Texas mostly opposes data centers."; the national data-center title (283 of
  341, 83%) is unchanged.
- **The national floor of 50 stays** (`HATES_MIN_MEETINGS`, 10 state, 3 city): a place still needs that many meetings
  where the public spoke for any conclusion; the strong test is on top of it.
- **"loves" mirrors "hates"**: `CaptionCopy.loves` is set on the same four topics as `hates` (data centers, Flock,
  license plate readers, pickleball).
- **One place decides.** `positionTemplate` uses the verbs only for a strong verdict, so the place's own conclusion (p) and
  a broader scope's headline shown for a thin place (p2) both follow the rule, on the broader scope's own counts.
- **Counted speakers alone no longer earn the strong verb.** The legacy rules (a) and (a2) have a count of public-against
  meetings but no share to test, so they always read "mostly opposes". Rule (a) now needs the meeting reading itself;
  counted speakers can still be appended to its basis, and the recorded-evidence minimum of #1289 still applies.
- **The page says so.** The method note behind "How to read this map · data table" says when the title uses "hates" or
  "loves" (`strongVerbNote`), built from the two constants. It is shown under the home maps and the topic story's
  map, and as a line under the Overview map of the data center story (`StoryScreenView`), for the topics that have the verbs.

This supersedes, for "hates": the rule (p) wording of [#1200](https://github.com/getcommunityone/open-navigator/issues/1200)
and [#1234](https://github.com/getcommunityone/open-navigator/issues/1234) ("hates" on any majority from the floor), the
"never hates" lower tier of #1224 (only for what sits under the new threshold), the (a) counted-speaker path of
[#989](https://github.com/getcommunityone/open-navigator/issues/989) / [#1190](https://github.com/getcommunityone/open-navigator/issues/1190),
and the p2 wording of #1316 ("Alabama hates data centers." now needs 20 meetings and 70% in Alabama). The earlier sections
stay as the history; the thresholds table below lists the new constants.

## Decision (17 Dec 2026, #4364): "hates" and "loves" need 75% (replaced by #4419)

The owner, after the neutrality rule ([#4310](https://github.com/getcommunityone/open-navigator/issues/4310)), first asked
for 90%. The same day, once neither data centers nor Flock passed it, they called 90% too high and set 75%.

- `STRONG_MIN_SHARE` is **0.75**. 15 of 20 passes; 14 of 20 doesn't. The floors (20 meetings, 50 nationally) are unchanged.
- Below 75% a majority reads "mostly opposes" or "mostly supports", or the topic's own words.
- On the local data of 17 December, data centers (171 of 197 meetings against, 87%) and Flock (70 of 90 against, 78%) both
  pass nationally. Flock has no recorded votes, so its title is "America hates Flock and license plate readers."
- The rule of #1781 below is unchanged: a strong verb gives way when more than half of the recorded decisions went the
  other way. 169 of 255 decisions went for data centers, so the national title stays "is divided on".

The 70% in the sections below is what applied on the dates they record.

## Decision (4 Dec 2026, #1781): one rule for the strong verb at every level

This extends the decision of December 3 above. The owner, on the home page: "we should be consistent in our wording rules
we should not use hate at the national level if it is not true use the nuance of the state level"
([#1781](https://github.com/getcommunityone/open-navigator/issues/1781)).

The home page read "America hates data centers." beside a map on which a third of the states leaned the other way, while
Alabama, with the same kind of record, read "Alabama is divided on data centers." The figures on December 4, 2026:

| | The nation | Alabama |
|---|---|---|
| Meetings read where the public spoke | 341 of 1,828 | 8 of 71 |
| Of those, the public mostly against | 283 (83%) | 6 |
| Decisions with a recorded vote, by which way they went | 7 for data centers, 5 against | 1 for |
| Title before | America hates data centers. | Alabama is divided on data centers. |

Both titles came from one check (#1289, #1290): a title that takes a side gives way to "is divided on" when the recorded
votes went the other way, and votes lean a way only with two thirds of the decisions. One decision is all of Alabama's,
so Alabama was divided. Seven of twelve is 58%, so the nation kept the strongest verb we have.

- **The rule.** A strong verb ("hates", "loves") is for a record with nothing pointing the other way. It needs the
  December 3 thresholds (the public spoke in at least 20 meetings, at least 70% leaned that way) **and** recorded
  decisions that did not go the other way more often than the public's way. When more of the scope's decisions went the
  other way than went the public's way, the title is "[Place] is divided on [topic]." and its basis ends with the votes
  ("Recorded votes went the other way: 7 of 12 decisions with a recorded vote went for data centers."). The same test
  runs for the nation, a state and a city on its own page (`voteMajoritySide` in `stanceEvidence.ts`, used by
  `checkAgainstRecord` in `storyCaption.ts`).
- **What is counted.** A decision counts by which way its vote went for the topic (`decisions_for`,
  `decisions_against`: a passed moratorium is against, a passed approval is for). A decision that went neither way is in
  neither count, so "7 of 12" is 7 of the 12 that went one way or the other. There is no minimum number of decisions:
  one is enough, as it already was for a title without a strong verb (Alabama's one decision). An even split changes
  nothing. A minimum is a choice still open to the owner.
- **A place shown a broader title shows exactly that scope's title** ([#1807](https://github.com/getcommunityone/open-navigator/issues/1807)).
  A town with too few meetings of its own is shown its state's conclusion (#1200, #1316). Each `wider` item of
  `GET /api/topics/{topic}/caption-facts` now carries `votes` (`decisions`, `decisions_for`, `decisions_against`: the same
  meaning and the same query as the top-level `votes`, scoped to the state), so the town's page runs the same test as the
  state's own page: the strong verb when nothing points the other way, "[State] is divided on [topic]." when more of the
  state's decisions went the other way, with the state's votes ending the basis line. A town and its state with the same
  facts read the same title. Between #1787 and #1807 such a title never took a strong verb; that rule is gone. An older
  server that sends no `votes` on a `wider` item still gets a title without a strong verb, since the test cannot be run.
- **A title without a strong verb is unchanged.** "Mostly opposes" and "mostly supports" still give way only when two
  thirds of the decisions went the other way (#1290). An even split of decisions changes nothing.
- **Today** the nation reads "America is divided on data centers." Alabama's title is unchanged.
- **The story's own line** under the national title ("our nation is clearly at a fever pitch of data center opposition")
  is shown only under a title that says "hates". Under "is divided on" the line is the one every divided place has, and
  under "mostly opposes" it is a plain line (on the method, or "the public has mostly spoken against ..." for the older
  rule that an older server's facts fall back to).
- **The page says so.** The note behind "How to read this map" (`strongVerbNote`) now states the whole rule: "The title
  says "hates" or "loves" only when the public spoke in at least 20 meetings, at least 70% of them leaned that way, and
  no more recorded decisions went the other way than went that way. A smaller majority reads "mostly opposes" or
  "mostly supports". Where more recorded decisions went the other way, it reads "is divided on"."

This supersedes the last sentence of the #1290 section below ("nationally the votes are mixed (7 for, 5 against), so the
title is "America hates data centers." again") and the "unchanged" national title in the December 3 section. Not settled
here: the map beside the title colors each state by its own speakers, a different measure from the meetings the title
counts ([#1677](https://github.com/getcommunityone/open-navigator/issues/1677)).

## Decision (27 Nov 2026, #1316): a place never borrows America's title

The owner, on `/stories/license-plate-readers?state=FL`: *"If florida is selected why is it showing america map and
national level header"*, and *"if there is not enough data to show at zip show city if not enough at city show county if
not at county show state"*. The step-up chain ends at the state. With a state or a city chosen, `pickCaption` no longer
uses the national entry of `facts.wider`: a thin state keeps its own title (Florida: "Florida weighed Flock and license
plate readers in 9 meetings."), and a city may still name its state's conclusion ("Alabama hates data centers."). This
replaces the national fallback of #1182 and #1200 for place scopes; the national page is unchanged. `TopicStory` also
passes `zoom` to `StoryStatesMap`, so a chosen state is drawn as that state rather than the national map.

## Decision (27 Nov 2026, #1330): every recorded position counts, public and official, and disagreement is headlined

[#1330](https://github.com/getcommunityone/open-navigator/issues/1330). The owner, on Alabama: *"how can we have 71 meetings
with 5 speakers — are we only counting public speakers? I thought we were counting all speakers and highlighting where they
disagree."* The #1289 minimum counted only hand-counted public speakers, so Alabama (0 counted) read "Not enough recorded
activity …" over a record that holds a position in 32 meetings.

- **Evidence.** A position is the public's (the meeting reading's `public_lean`: against, for or split) or officials' (the
  same reading's `official_lean`: against or for at P >= 0.7, divided otherwise), plus hand-counted speakers and recorded
  votes. Named supporters and opposers on each decision come from #1327's `supported_by` / `opposed_by`.
- **Minimum.** `STANCE_MIN_POSITION_MEETINGS = 5` meetings with any recorded position, public or official, or 3 decisions
  with a recorded vote (or 5 hand-counted speakers). Below all three: "Not enough recorded activity on [topic] to say.", and
  the facts count the meetings with a position. Any topic with a loaded reading is held to it, not only data centers.
- **Alabama, recomputed (27 Nov 2026):** 32 meetings with a position clear the minimum; the public's reading leans against
  (6 of 8), the one recorded vote went for data centers, so the title is **"Alabama is divided on data centers."**
- **Disagreement.** Where the reading found officials siding against the public (`officials_sided_against_public`), the
  Overview and the Who spoke up screen say so: "In Georgia, officials sided against the public in 11 of 27 meetings where
  both took a side." The count opens those meetings (`GET /api/data-centers/disagreement-meetings`, the #1296 drill
  pattern); the Who spoke up screen headlines it.
- **Who spoke up names who.** "Public: 6 against · 2 split (8 meetings)" and "Officials: 7 against · 8 for · 13 divided (28
  meetings); recorded votes: 1 decision for, 0 against; named supporters N · opposers M". The hand-counted figures follow
  under "Speakers counted by hand".

Contract: caption facts add `official_against_meetings`, `official_for_meetings`, `official_divided_meetings`,
`position_meetings`, `both_position_meetings` (null when the reading isn't loaded); new
`GET /api/data-centers/disagreement-meetings?state=&city=&limit=&offset=` (`total` equals `disagreement_meetings`).

## Decision (27 Nov 2026, #1290): votes read by which way they went; speaker sources reconciled; the topic is the noun

[#1290](https://github.com/getcommunityone/open-navigator/issues/1290) revises #1289 below; the reasons are in
[Story vote direction, speaker sources and phone fit](story-vote-direction-and-phone-fit.md).

- **Votes.** The vote check reads which way each tallied vote went for the topic (`data_center_decision.vote_side`: a passed
  moratorium is against, a passed approval or delay is for) and leans a way only with two thirds of the decisions. This
  answers #1289's caveat below; nationally the votes are mixed (7 for, 5 against), so the title is "America hates data
  centers." again.
- **Speakers.** Where our captions hold public comments, the facts say "no speaker’s side is recorded …, and the 62 public
  comments in our captions are not sorted by side yet", never "no public speakers" (#1313's reading line, which names its own
  source, follows).
- **Title.** #1313 put the topic control in the insufficient title; #1290 does the same for every topic's conclusion wording,
  which marks the topic's place (`{T}`), so no title shows the control in brackets ("America mostly wants [water
  fluoridation] ended.").

## Decision (27 Nov 2026, #1289): the stance headline agrees with the recorded votes, and needs a minimum

[#1289](https://github.com/getcommunityone/open-navigator/issues/1289). The owner found the Alabama page reading
"Alabama mostly opposes data centers." while its only recorded decision passed 8 for, 1 against and no public speakers were
found in 24 meetings reviewed. The title rested on the AI reading of 8 meetings alone (6 against, 2 split; the #1224 lower
tier).

After the rules below pick a caption, the scope's **recorded** activity checks it (`utils/stanceEvidence.ts`):

- **The minimum.** A stance caption (`position`, `sentiment`, `disagreement` and the `wider_*` kinds) needs at least
  **3 decisions with a recorded vote** or at least **5 hand-counted public speakers** in the scope. Below both, the title
  is **"Not enough recorded activity to say."** (kind `insufficient`), and the basis gives the facts first ("One decision
  passed 8–1; no public speakers in 24 meetings reviewed.") and then the AI reading as it stands. The numbered points under
  the title, which carry editorial leads such as "Communities are saying no.", are hidden for such a scope. A broader
  scope's title (`wider_*`) is not shown in its place: the page is about the place the reader chose.
- **Agreement with the votes.** A caption that claims a side for its own scope (`position` for or against, `sentiment`)
  must not take the side opposite the scope's recorded votes (votes for against votes against, summed over its decisions).
  When it would, the title becomes "[Place] is divided on [topic]." and the basis adds "Recorded votes: 79 for and 10
  against, in 12 decisions." Nationally this turns "America hates data centers." into "America is divided on data
  centers." (283 AI-read meetings against, 18 of 29 counted speakers against, recorded votes 79–10 for, on 27 Nov 2026).
  The Overview's speaker line (`overviewLean`) follows the same rule.
- **Nothing reviewed yet.** For data centers, a scope with no meeting reviewed (the API sends `speakers` and `votes` as
  null) counts as nothing recorded, so it is below the minimum too. Only an older server, which sends no `votes` field at
  all, keeps the earlier behaviour.
- **Topics with no hand counts or votes.** Only data centers keep counted speakers and votes
  (`data_center_meeting_position`). A topic with neither on record is not held to the minimum, since there is nothing to
  count for it yet; its title still rests on the AI reading alone.

Caveat, stated so it can be revisited: a vote "for" means the motion passed, and a motion can itself restrict data centers
(a moratorium or a strict ordinance). Summed votes are the owner's proxy for which way officials went until decisions carry
a direction of their own.

Update (27 Nov 2026, #1313): the title reads "Not enough recorded activity on [data centers ▾] to say.", with the topic
as an inline control. It used to be "… to say ( ▾ )." with an empty picker in brackets. The basis names each source and its
scope, so the two lines can't contradict: "One decision passed 8–1; no public speakers in 24 meetings reviewed by hand. A
reading of all 71 meeting transcripts found the public speaking on data centers in 8 (6 against and 2 split)." With no
public comment found it says so, and it adds how many meetings are not read yet.

Contract: `GET /api/topics/{topic}/caption-facts` adds `speakers.meetings_reviewed` and
`votes: {decisions, for, against} | null` (data centers only; null when no meeting in scope was reviewed).

## Decision (27 Nov 2026, #1224): the selected place gets its own title from 5 meetings, and the topic is always a control

The owner, on a phone at `/stories/data-centers?state=AL`, where the title read "America hates data centers." while
Alabama was selected:

> "If Alabama is selected, it should say Alabama hates, with the opportunity to change, and should be able to change data
> centers; now only 1 option."

`pickCaption` now has a lower tier between "hates" and the broader fallback. The titles stay the short conclusion
(the decision below), and the place word is the inline place control:

| Meetings where the public spoke (the place's own AI reading) | Title |
|---|---|
| At least the `HATES_MIN_MEETINGS` floor (10 in a state, 50 nationally, 3 in a city), majority against, a "hates" topic | "[Alabama] hates data centers." (unchanged) |
| At least the floor, otherwise | "[Ohio] mostly favors gun limits." / "… is split on …" (unchanged) |
| `LEAN_MIN_MEETINGS` (5) up to the floor, more than half on one side | "[Alabama] mostly opposes data centers." / "[Ohio] mostly favors gun limits.": the topic's own words (`againstTitle` / `forTitle`), never "hates" |
| 5 up to the floor, no side over half | "[Ohio] is split on gun control." |
| Under 5 | Today's fallback: the nearest broader conclusion as the title, the place's own facts in the basis, its place control in the subhead |

The basis line carries the count ("Most meetings were against data centers: 6 of 8 where the public spoke."). "Hates" on
the place's own hand-counted speakers (rule a) still outranks the lower tier.

The topic in the title is always a control (`withTopicBlank`): on the topic phrase when the words name it, otherwise in
brackets before the full stop ("Ohio mostly favors gun limits (gun control ▾)."). It lists every live story, the Data
Center Story and each topic story (`storyTopicOptions`), never a coming-soon topic, the same list on every story page.
Choosing one opens that story on its Overview with `?state=&city=` kept (`storyStartHref`).

## Decision (26 Nov 2026, #1234): the title is the short conclusion only, no "AI reading" text

**This decision overrides the title wording in the older sections below** (#1182 "America hates data centers; Tuscaloosa,
Alabama brought them up in 2 meetings.", #1200 "…: the public was against them in 283 of 341 meetings where it spoke (AI
reading)."). The owner, on the live site on a phone, 26 Nov 2026:

> "This title is terrible, we need the simple America hates conclusion we had before."
> "If you are in Tuscaloosa scope it should not say the United States."
> "This should not have same title twice and AI reading is garbage text, remove it."

What `pickCaption` now returns, for every title (home cards, story header, `/stories` cards, topic stories):

- **The title is only the conclusion sentence**, about 60 characters at most, nothing appended: "America hates data
  centers.", "Alabama hates data centers." (only when Alabama's own reading passes its floor), "America hates Flock and
  license plate readers.", "America is split on short-term rentals.", "California mostly wants limits on short-term
  rentals." (the predicate is the topic's `againstTitle` / `forTitle` in `utils/topicPositions.ts`; a topic without them
  says "mostly opposes / mostly supports [topic]"). "hates" stays limited to data centers, Flock / plate readers and
  pickleball. A topic without "hates" whose (a) passes says "[Place] mostly opposes [topic]." (no count). No counts, no
  "(AI reading)", no "; [place] brought them up …" clause.
- **A place whose own reading is under the floor** (`wider_position`, `wider_sentiment`) gets the nearest broader
  conclusion as that same simple sentence ("America hates data centers." at Tuscaloosa), so the title says what the map
  beside it shows. The place's own facts open the basis line ("Tuscaloosa, Alabama talked about data centers in 2
  meetings. Of its 2 meetings read, the public spoke in 1, under the 3 a conclusion of its own needs. Across America, the
  public was against data centers in 300 of 340 meetings where it spoke. …"), and the subhead starts with the place
  ("Tuscaloosa, Alabama hasn't had enough public comment on data centers to call. Showing America.", #1285; before: "Tuscaloosa, Alabama has too few meetings where the public took a side for a conclusion of its own; the title is
  America's."). No "In the United States," lead is added anywhere.
- **No conclusion anywhere**: the count titles stay ("California and North Carolina took up guns most: 659 and 585
  meetings.").
- **Counts move to the basis**, which opens with the conclusion's count ("The public was against data centers in 283 of
  341 meetings where it spoke.") and then the full split.
- **No "AI reading" sentence text** in any title, subhead or basis line: "(AI reading)", "AI reading of each meeting's
  transcript: …" and "with an AI reading" are gone ("Of 1,828 meetings read nationwide, …", "Of its 71 meetings read,
  …", "20 of 700 meetings have a reading so far"). One plain disclosure stays where a reader can find it: the map legend
  and its **How to read this map** note ("The AI reading is a classifier's reading of each meeting's transcript, not
  counted speakers."). Compact chips stay ("AI reading" on milestone cards and the home topic tiles).
- **The title is said once.** The story header states it; the Overview screen never repeats it but leads with its own
  count of the record ("A data center came up in 17 meetings in Texas.", kicker "First, where are they?"), via
  `distinctHeadline(title, ...candidates)` in `utils/dataStory.ts`, which a topic story's Overview can reuse.
- **The home title's place control** (#1212): on the place word when the title names the scope ("[America ▾] hates data
  centers."). When it names a broader place (or, nationally, the leading state), `splitCaptionAtPlace` returns null and
  the control goes in the line under the title, on the place where that line names it, else as "Showing [place ▾]"
  (`HomeStorySubhead`; on the story, the cover's subhead).

Before and after, live data 26 Nov 2026 (data centers):

| Scope | Before | After |
|---|---|---|
| National | America hates data centers: the public was against them in 283 of 341 meetings where it spoke (AI reading). | America hates data centers. |
| `?state=AL` | America hates data centers: the public was against them in 283 of 341 meetings where it spoke (AI reading); Alabama brought them up in 71 meetings. | America hates data centers. (subhead: "Alabama hasn't had enough public comment on data centers to call. Showing America.") |
| `?state=AL&city=Tuscaloosa` | America hates data centers: … (AI reading); Tuscaloosa, Alabama brought them up in 2 meetings. | America hates data centers. (subhead starts "Tuscaloosa, Alabama …", the place control) |
| `?state=TX` | Texas hates data centers: the public was against them in 17 of 18 meetings where it spoke (AI reading). (header and Overview) | Texas hates data centers. (header only; Overview: "A data center came up in N meetings in Texas.") |

## Decision: one title, five rules, real counts only

`pickCaption(topic, facts, scope)` in `web_app/src/utils/storyCaption.ts` returns `{kind, template, place, basis, ai}`. The
template keeps the place and topic as blanks, so one title serves the story header on `/stories/<topic>` (`DataStory.tsx`,
`TopicStory.tsx`), the home story card (`HomeDataStories.tsx`) and each tile on the `/stories` index, all scoped to `?state=&city=`. `facts` comes from
`GET /api/topics/{topic}/caption-facts?state=&city=` (`api/routes/topic_caption_facts.py`). The picker ignores facts for
any scope other than the one shown, so the scope label and the numbers always match.

The owner (26 Nov 2026) wants the conclusion style as the one title: "[Place] hates [topic]." or "[Place] is divided on
[topic].", and the record's volume otherwise. The rules, in order; each needs its own counts and otherwise falls through
(CLAUDE.md, No Fabricated Data):

| # | Kind | Title | Needs | Source |
|---|------|-------|-------|--------|
| a | `sentiment` | "[America] hates [data centers]." | Confident public-against meetings at volume (AI reading), or the counted-speaker gate | `data_center_meeting_lean` / `topic_meeting_lean`; `data_center_meeting_position` |
| b | `disagreement` | "[America]'s public and officials are divided on [data centers]." (counted speakers split: "The public in [America] is divided on [data centers].") | Officials sided against the public at volume (AI reading), or counted speakers split | the lean marts; `data_center_meeting_position` |
| r | `state_rising` (**off**, #2676) | **Off until #2620:** `captionFlags.rising` is false because the tagger never scanned 2025 OpenPublica or any LocalView transcripts, so every rise is inflated. "[America]'s fastest-rising state on [short-term rentals] is Texas: up 2.4 times on last year." / "[Ohio] is talking about [short-term rentals] more and more: up 80% on last year." | #2464: this calendar year's share of recorded meetings over last year's (the `topicsYoy` rule, so more recordings never read as growth), from both years' real counts: `STATE_GAP_MIN_MEETINGS` this year, `RISING_MIN_LAST_YEAR_MEETINGS` last year, at least `RISING_MIN_GROWTH`; nationally the fastest state leads the next by `RISING_MIN_LEAD`. A missing year means no trend title. No city title (the counts are the state's) | caption-facts `states[].meetings_*_year` / `recorded_*_year` (`topic_meeting_year` over `recorded_meeting_year`) |
| c | `state_gap` (**off**, #2707) | **Off until places compare on shares (#2620):** `captionFlags.gap` is false. Meetings per 100,000 residents ranked our coverage, not the state (South Dakota led jobs and workforce on 7,600 recorded meetings; on the share of recorded meetings it was about seventh), and `CLAUDE.md` compares places only on shares. "[America]'s most talkative state on [short-term rentals] is Oregon." / "[Ohio] talks about [pickleball] more than any other state." / "… the second most of any state." | #2464 conclusion first: the rank is the title, and the count, the rate per 100,000 residents and "Rates use Census ACS population." are in the basis; a title never says "population". Ranking unchanged (#2094): a clear lead in meetings per 100,000 residents; a near tie names both ("… states on [T] are A and B."); states under `STATE_GAP_MIN_MEETINGS`, or without a population, are left out. The city scope ranks places by meetings ("[Orlando, Florida] talks about [T] more than any other place in Florida.") | browse transcript-count marts, `data_center_meeting_mention` |
| c2 | `state_least` | "[Ohio] talks about [pickleball] less than any other state." | #2464, state scope: the lowest rate of all listed states, only when at least `LEAST_MIN_STATES` are listed and every one has a population (a state not listed has no meetings, so would be lower still), and the state has `STATE_GAP_MIN_MEETINGS` | same |
| d | `volume` | "[Florida] took up [short-term rentals] in 47 meetings." For data centers (#3012): "[Alabama] has 109 meetings whose records mention [data centers]." | Any meetings. The ⓘ (#2713) gives the count and how it was counted; for the nation or a state, this year's topic meetings out of all meetings on record with the share, only past the trend floors (20 on record, 3 on the topic; a city's figures would be its state's, so none); and that the count is a floor, since some transcript collections are not yet searched for topics. A data-center count says it is a term match: a meeting counts when its records mention data centers, including a city's own server room or a software contract. | same, plus caption-facts `states[].meetings_this_year` / `recorded_this_year` |
| e | `question` | The topic's question | none. The ⓘ (#2713) says there are not enough recorded meetings in the scope to say more yet, with no number | none |

The basis line under the title gives the numbers. For (b) it reads "In 23 meetings across 10 states, officials were mostly
for data centers while most public speakers were against (AI reading)." (#4566) Every AI reading says "(AI reading)" in the basis, and a tile (which
shows no basis) is prefixed **AI reading**.

**Only the confident "against" reading is used** (titles: superseded 26 Nov 2026, #1200, below). Jev's "for" and "mixed" labels were unreliable in hand checks
([Data center meeting lean](data-center-meeting-lean.md)), so they are never counted and never used in a ratio, and (a) is
a count of confident against-meetings, not a share of meetings read.

The caption and the Positions screen count the same confident-against meetings. Caption-facts
(`topic_caption_facts.build_lean_sql`) and positions `scope_lean_totals` (`data_centers.build_scope_lean_totals_query`)
give the same `public_against_meetings` and `public_against_states` at national, state and city level. This is checked
on Postgres by `tests/db/test_caption_positions_against_parity_2162.py` (#2162): meetings with no state, a low-confidence
opposed lean, the county and school district beside a city, and a same-named city in another state are all handled the
same way. Caption-facts also serves `public_for_meetings`, `public_mixed_meetings` and `public_spoke_meetings`, which no
frontend surface reads. They are kept (2026-12-15, #2162): dropping them would save nothing, and the same names are used by other
endpoints and the generated API types.

**"Hates" only where "against" has one direction.** For data centers, Flock and plate readers, and pickleball, a public
against is against the thing. ~~For guns, short-term rentals and fluoridation the public can be against the thing or
against limits on it, so (a) is skipped for them~~ (superseded 26 Nov 2026, #1182, below); (b) still applies, because
officials and the public disagreeing needs no direction.

## Decision: the title says what the map shows (#1182)

The owner (26 Nov 2026): "Say what the map says". At `?state=AL&city=Tuscaloosa` the home title read "Tuscaloosa, Alabama
talked about data centers in 2 meetings." beside an almost all red national map (public mostly opposed, AI reading).

- **(a2) `wider_sentiment`.** When the place's own reading fails (a) and (b), the picker tries the broader scopes in
  `facts.wider` (city: the state, then the country; state: the country) and takes the first whose confident
  public-against meetings pass (a) at that scope's floor (10 state, 50 national). The title names that scope as text and
  keeps the place as its blank: "America hates data centers; Tuscaloosa, Alabama brought them up in 2 meetings." With no
  meetings in the place the tail is "has none on record yet". The basis gives the broader count, then the place's own
  reading as it is: "has no AI reading of its own yet", "None of [place]'s N meetings with an AI reading read as mostly
  against.", or "6 of Alabama's 71 meetings with an AI reading read as mostly against, under the 10 a reading of its own
  needs." (never "too few readings" for a place with many readings that aren't against); the subhead names only what the broader scope's public mostly opposed. It is an AI
  reading (`ai: true`). It runs after the place's own (a) and (b) and before (c), because (c) and (d) describe volume
  while the map beside the title is coloured by lean.
- ~~**"Leaned against" for the other topics.**~~ (wording superseded 26 Nov 2026, #1190, below; the rule stands) `topic_meeting_lean` (#1126) fixes which way "for" points for each topic
  (allowing short-term rentals, keeping fluoride, building lanes; for guns, the proposal before the body, superseded by #1237: gun limits vs gun rights), so a confident
  "against" now has a stated direction. Those topics get (a) with "leaned against" (`CaptionCopy.against`) on the same
  thresholds, never "hates"; guns reads "leaned against what was proposed on guns". When (b) also passes for such a topic,
  "is divided" leads, as before.
- **API.** `GET /api/topics/{topic}/caption-facts` adds `wider` (`CaptionWiderLean[]`: `level`, `state_code`, `state`,
  `lean_meetings`, `public_against_meetings`, `public_against_states`, `disagreement_meetings`), read with the same lean
  SQL at the broader scope; a scope with no reading loaded is left out, and national scope has `wider: null`.
- **Keyword false hits are never read (15 Dec 2026, #1717).** A meeting the lean mart flags `excluded_no_item` (the
  reading found no item on the topic: `outcome_group = 'no_item'` at P >= 0.7, #1136) is not a meeting read and carries
  no public or official position. One fragment, `LEAN_COUNTED_SQL` (`api/routes/topic_caption_facts.py`), applies the
  rule in caption-facts (`build_lean_sql`: `lean_meetings` and every position count) and in the public step of
  `/outcomes`; the meeting list already left those meetings out (`LEAN_NOT_EXCLUDED_SQL`, `api/routes/data_centers.py`).
  Before this, caption-facts counted them, so "meetings read" (and any of them with a public position) was a little
  higher than the meeting list. How many rows carry the flag, and how many of those had a position, is a read-only
  warehouse count still to be recorded on #1717.
- **Start button.** `storyStartLabel(topic, label)` names the topic and the place: "Start the data center story for
  Tuscaloosa, Alabama", "Start the license plate cameras story" nationally (the topic's caption name is "license
  plate cameras" since the release review of v1.0.0-rc.1, 2026-12-18).

Titles on 26 Nov 2026 (local warehouse): national data centers "America hates data centers." (283); Flock and license
plate readers "America hates Flock and license plate readers." (186 confident public-against meetings, over the floor of
50 since the #1126 run); water fluoridation "America leaned against water fluoridation." (81); Alabama "America hates
data centers; Alabama brought them up in 71 meetings." (Alabama 6, under 10); Tuscaloosa as above.

## Decision: plain words for the AI reading, never "leaned" (#1190)

The owner (26 Nov 2026), verbatim: "leaned against is terrible title nobody including me knows what that means". The
figure behind the phrase is Jev's reading of each meeting's transcript: whether the members of the public who spoke were
mostly against, mostly for or split on the topic (`topic_meeting_lean`, `data_center_meeting_lean`). The copy now says that.

- **Titles for topics without "hates"** (everything but data centers, Flock and license plate readers, and pickleball) lead
  with the count: "In 81 meetings, the public mostly opposed water fluoridation."; at a place, "In 12 meetings in Arizona,
  the public mostly opposed short-term rentals." Gun control says "the public mostly opposed local gun-control measures", because
  opposing could mean opposing guns or opposing gun limits (`CaptionCopy.opposed`, which replaces `CaptionCopy.against`).
  Because the title states the AI count, it needs the meeting reading itself; "hates" may still rest on counted speakers.
  The "[Place] hates X." titles are unchanged.
- **The wider-scope fallback** (#1182) keeps "America hates data centers; Tuscaloosa, Alabama brought them up in 2
  meetings."; without "hates" it reads "Across America the public mostly opposed water fluoridation; Tuscaloosa, Alabama
  brought it up in 2 meetings."
- **Basis lines**: "In 283 meetings across 32 states, the public mostly opposed data centers (AI reading of each meeting's
  transcript)." The place's own reading: "Of Tuscaloosa, Alabama's 2 meetings with an AI reading, none had a public mostly
  opposed." or "Of Alabama's 71 meetings with an AI reading, 6 had a public mostly opposed, under the 10 a title of its own
  needs."
- **Maps, hover cards and tables**: "Public mostly opposed", "Public mostly supported", "Public split" (was "Mixed"),
  "AI reading: the public mostly opposed in 8 meetings."; "Officials sided against the public" stays. The unit matrix's
  public groups use the same three words.
- Copy only: column, field and table names (`public_against_meetings`, `topic_meeting_lean`) are unchanged.

Titles on 26 Nov 2026 after the change (local warehouse): water fluoridation "In 81 meetings, the public mostly opposed water
fluoridation." (was "America leaned against water fluoridation."); data centers "America hates data centers." and, at
`?state=AL&city=Tuscaloosa`, "America hates data centers; Tuscaloosa, Alabama brought them up in 2 meetings." (unchanged
titles, new basis wording). Guns (0 confident public-against meetings of 20 read) and short-term rentals (1 of 19) do not
reach the national floor of 50, so they keep their volume titles ("California and North Carolina took up gun control most: 659
and 585 meetings.", "California took up short-term rentals in 570 meetings, more than any other state.").

**No zero clauses.** No title or basis states a zero ("0 spoke for"): a zero clause is left out (owner rule).

**Superseded by #2094 (owner, 6 Dec 2026): states are ranked per 100,000 residents.** Raw counts made the biggest states
always lead ("California led with 731"), so the national and state `state_gap` headlines now rank by meetings per 100,000
residents, using the Census ACS population the caption facts already carry (`CaptionStateCount.population`). The basis line
names the next state with its rate, says "Rates use Census ACS population.", and keeps the coverage caveat (meetings on
record vary by state). The paragraph below records the earlier reasoning.

**No per-resident claim (earlier decision, superseded).** An earlier draft named the state with the most meetings per resident (guns: South Dakota, 268
per million). Meeting coverage varies hugely by state, so a per-resident rate measures our coverage, not the state's
interest. It was dropped. When the top two states are within `STATE_GAP_MIN_RATIO` of each other, both are named: "California
and North Carolina took up gun control most: 659 and 585 meetings."

## Decision: "Gun control", with two named sides (#1237)

The owner (26 Nov 2026), on the guns map legend "Opposed the gun proposal / Backed the gun proposal / Split": "On guns how
are you defining oppose? We should probably label it gun control. I can't tell what we are doing and don't trust it."
and "These titles are terrible. Is the proposal control or rights expansion? Define it better."

- **The topic shows as "Gun control"** on the home tile, the /stories card, the story eyebrow, the Start button
  ("Start the gun control story"), the tab ("Gun control — Data story | CommunityOne Navigator"), Next story labels and titles
  (`CAPTION_COPY.guns.topic` = "gun control"). The names come from the web copy layer (`homeTopicTiles.ts`,
  `topicStories.ts` `TOPIC_COPY`, `storyCaption.ts`), not the `curated_topics` seed: the seed's "Guns" is denormalized
  into `meeting_topic_link.link_label` and the browse/search marts, so renaming it would mean rebuilding those marts and
  the Neon copy for a label the story surfaces already override. Browse Topics and search keep the catalog's "Guns".
  The topic id (100005), slug and `/stories/guns` are unchanged.
- **Two named sides, not for/against a proposal.** The stored readings were written by the gun-control question
  (`question_version` `48468cc5296e`): `mostly_supportive` = asking for a limit on firearms, **"Favor gun limits"**;
  `mostly_opposed` = defending gun rights, opposing the limit, or backing a Second Amendment sanctuary or other
  rights-expansion resolution, **"Favor gun rights"**. Split stays "Split"; missing reads "No reading yet, or the public
  didn't speak on it".
- **The map's "How to read this map" note defines both sides and what isn't counted:** "Gun limits = a local measure
  restricting firearms (where they may be carried or fired, sales, ranges or shops near homes, storage). Gun rights =
  opposing such limits or backing a Second Amendment sanctuary or rights-expansion resolution. Not counted: police
  service weapons, ShotSpotter, tools called guns."
- **Titles** follow whatever title rule is in force, with the topic's words: "In Ohio, most meetings that took up gun
  control favored gun limits: …", "Ohio is split on gun control …". Main's `topic_lean.py` still holds the earlier
  "proposal before the body" question; committing the data-writing one is
  [#1239](https://github.com/getcommunityone/open-navigator/issues/1239), and a skipped vitest turns on once it lands.

**18 Dec 2026 (#4567): shown as "Firearms".** The release review of v1.0.0-rc.1 flagged "Gun control" as one side's
term (the AGENTS.md rule on plain, measured words, #4493). The topic now shows as **"Firearms"** everywhere the list
above names (tile, card, eyebrow, tab "Firearms in Alabama — Data story", Next story), and `CAPTION_COPY.guns` reads
"firearms" with "local limits on firearms" in the legacy basis line. The two named sides are unchanged. The position
titles now name the side in the same words for both, so the topic word can never stand for one side: "residents who
spoke on firearms favored gun limits" / "… favored gun rights" (`topicPositions.ts`, `againstTitle` and `forTitle`).
The slug, topic id and `/stories/guns` stay. The text above keeps the earlier name as the record of what was decided.

## Decision: each topic's position in its own words, and the place's conclusion in the title (#1200)

The owner (26 Nov 2026), with a phone screenshot of `/stories/guns` (an all-grey map, title "California and North
Carolina took up guns most: 659 and 585 meetings."): "We need for, against, neutral and missing — use best words
available — for positions on each of our topics, and state the conclusion summary position in the state in headline."

- **One vocabulary.** `web_app/src/utils/topicPositions.ts` holds each topic's words for the four positions, restating
  the stance Jev was asked about in `llm.typesafe.topic_lean.TOPICS` (data centers: their own screen). A vitest reads
  `topic_lean.py` and fails if a topic has no words, or if guns or short-term rentals stop following its stance.

  | Topic | Against | For | Neutral | Missing |
  |---|---|---|---|---|
  | Data centers | Against data centers | For data centers | Split | No AI reading yet / Public didn't speak on it |
  | Short-term rentals | Want limits on short-term rentals | Want to allow short-term rentals | Split | same |
  | Flock and license plate readers | Against the cameras | For the cameras | Split | same |
  | Gun control (`guns`) | Favor gun rights | Favor gun limits | Split | No reading yet / Public didn't speak on it |
  | Pickleball | Against the courts | For the courts | Split | same |
  | Water fluoridation | End fluoridation | Keep fluoride in the water | Split | same |
  | Bike lanes | Against the bike lanes | For the bike lanes | Split | same |

  Gun control names both sides instead of for/against a "proposal" (#1237, below).
- **Neutral and missing are kept apart.** Per meeting (AI reading): against = mostly opposed with P ≥ 0.7; for = mostly
  supportive with P ≥ 0.7; **split** = mixed, or a for/against lean under P 0.7 (the public spoke but no confident side);
  **missing** = no reading yet, or read and the public didn't speak on the topic. A label outside the question's choices
  is in none of the four (#1204). The grey on the map says "No AI reading yet, or the public didn't speak on it", and the
  note under it defines split.
- **Rule (p) `position`, before every other rule.** With at least `HATES_MIN_MEETINGS` meetings where the public spoke
  (for + against + split; 50 national, 10 state, 3 city), the title states the place's conclusion with the count:
  - a side with more than half: "In Ohio, most meetings that took up gun control favored gun limits: 41 of 63
    where the public spoke (AI reading)."; nationally "Across America, most meetings that took up short-term rentals
    wanted limits on short-term rentals: …";
  - against, for data centers, Flock and license plate readers, and pickleball only: "America hates data centers: the
    public was against them in 283 of 341 meetings where it spoke (AI reading).";
  - no side over half: "America is split on short-term rentals (AI reading of 641 meetings where the public spoke)."
  The denominator leaves out meetings where the public didn't speak: they hold no position. The basis line gives every
  count, larger first and no zeros: "AI reading of each meeting's transcript: of 1,203 meetings read nationwide, the
  public spoke in 221 (186 against the cameras, 19 for the cameras and 16 split). In 982 it didn't speak on it."
- **(p2) `wider_position`.** It takes (a2)'s place: after the place's own (a) and (b), so counted speakers can still give
  a place its own title ("Ohio hates data centers."), and before the volume rules. A city or state below the floor then
  takes the nearest broader scope with a conclusion, named: "America hates data centers: … (AI reading); Tuscaloosa, Alabama brought them up in 2 meetings."
- **Too few.** Below the floor the earlier rules run (with (p2) in (a2)'s place, since the against-only (a2) could
  contradict a broader scope that is split), and the line under the title says how far the
  reading has got: "20 of 7,623 meetings have an AI reading so far; the public spoke on guns in 1, too few for a
  conclusion." or "No meeting in Ohio has an AI reading of the public's position yet." (only when the reading loaded
  and found none: caption-facts sends `lean_meetings: 0` then, and null when the read failed, which adds no line).
  Readings whose label is outside the question's choices (#1204) are said as such ("113 meetings more have a reading in
  labels this page can't show yet."), never as "not read yet".
- **Supersedes** "Only the confident 'against' reading is used" (#1125) for titles: the owner asked for for, against and
  neutral. The for and split readings are still unverified by hand check (2 of 4 right for data centers), so every title
  and basis says "AI reading". The national subhead of a "hates" conclusion keeps the story's own subhead.
- **API.** caption-facts adds `public_split_meetings` and `public_silent_meetings` and fills `public_for_meetings` for
  data centers too; each `wider[]` entry adds the same three. state-map adds `silent_meetings` per state, and
  `no_side_meetings` is the split count above.
- **Unit matrix.** `GET /api/data-centers/meeting-mentions` rows serve `ai_public_lean` with a lean under P 0.7 as `mixed`,
  so the matrix's "By who spoke" groups match the title's split.
- **Where the words show.** Topic map legend, hover line and data table (`StoryStatesMap`'s `positions` prop, with a
  "Public didn't speak on it" column), the Data Center Story's unit matrix "By who spoke" groups (`sideLabelsFor`), and
  the Overview, which states the same title.

## Decision: the "Who spoke" screen names the group it counts (#2161)

The positions screen of a topic story and its bars (`TopicPositionsBreakdown`) take the same three-way `Who` as the title
(`whoOf`, #2158) instead of a yes/no "all sides" flag. Under Compare: Officials (`side=council`) they say "voting
officials" ("Officials in Alabama are divided on data centers.", "12 of 20 meetings where voting officials took a side",
"No official took a side"), never "the public", because the counts are officials' readings. The words live in
`utils/positionsScreen.ts` (`positionsHeadline`, `positionsContext`) and are tested for public, all and council.

## Thresholds and why

| Constant | Value | Why |
|----------|-------|-----|
| `LEAN_MIN_MEETINGS` | 5 | Meetings where the public spoke before a place gets its own lean or "divided" title below the national floor (owner, 27 Nov 2026). Five is a handful of separate meetings, not one night. A city's floor is already 3, so it is unchanged. The data-center points use it as the fewest meetings a place's own figure may rest on (#4419). |
| `LEAN_MIN_READ_SHARE` / `LEAN_MIN_SHARE` | 0.5 / 0.6 | A lean title only when at least half of the scope's meetings on the topic are read and the winning side is at least 60% of the meetings where residents spoke (owner, 17 Dec 2026, #4419; replaces `STRONG_MIN_MEETINGS` 20 and `STRONG_MIN_SHARE` 0.75 of #1711 and #4364). The read set is chosen by worth, not at random, so it can't speak for a place. |
| `HATES_MIN_MEETINGS` | 50 national, 10 state, 3 city | Confident public-against meetings before "hates" leads. Fifty across the country, ten in a state and three in one place are each a pattern, not one heated night. Nationally 283 data-center meetings pass; Georgia 37; Arizona 14. |
| speaker basis gate | ratio 2, 10 speakers | Carried in `STORIES['data-centers'].speakerBasis` (#1714 removed the unused fixed headline, `storyConclusion`, and `useStoryConclusion`; #4419 removed the strong verbs): counted speakers against at least twice for, at least 10 speakers, used for the basis sentence and overview speaker floor. |
| `DISAGREEMENT_MIN_MEETINGS` | 10 | Ten separate meetings where officials sided against the public. Nationally 23 data-center meetings pass (10 states), but (a) leads there. |
| `SPLIT_MIN_SPEAKERS_PER_SIDE` | 10 | The same floor as the headline's `minSpeakers`, applied to each side. |
| `SPLIT_MIN_MINORITY_SHARE` | 0.35 | Below about a third the smaller side is a minority, and the stance is lopsided, not split. |
| `STATE_GAP_MIN_RATIO` | 1.25 | A state is named alone only when its rate per 100,000 residents leads the next state's by a quarter or more; below that the two are named together, since a lead of a few percent is within coverage noise. |
| `STATE_GAP_MIN_MEETINGS` | 50 | A rate built on a handful of meetings is noise. A state under it is left out of the ranking, as is a state with no population on record. |
| `STATE_RANK_MAX` | 3 | "The 2nd / 3rd most of any state" is worth saying; 7th is not. A tie gives no rank. |
| `PLACE_GAP_MIN_MEETINGS` | 10 | A city is ranked among its state's places only with ten meetings or more, and only when strictly ahead of the next place. |
| `RISING_MIN_GROWTH` | 1.5 | #2464: a rise is a headline only at half again last year's share or more; smaller moves are within coverage noise. |
| `RISING_MIN_LAST_YEAR_MEETINGS` | 10 | A rise measured from a handful of meetings ("up 30 times") is noise. |
| `RISING_MIN_LEAD` | 1.25 | Nationally, the fastest state is named only when its growth is a quarter more than the next state's (the same margin as `STATE_GAP_MIN_RATIO`). |
| `LEAST_MIN_STATES` | 50 | "Less than any other state" must hold against every state, so every state has to be listed with a population. |

Every state-gap basis says that how many meetings are on record varies by state, because coverage, not only interest,
drives the counts.

## Where the counts come from

- **Data centers:** meetings are distinct `video_id` in `data_center_meeting_mention`, the figure the Data Center Story
  already shows; speakers from `data_center_meeting_position`; AI readings from `data_center_meeting_lean`.
- **Other topics:** `browse_transcript_count`, `browse_entity_state_transcript_count` and
  `browse_entity_place_transcript_count` (entity_type `topic`). For curated topics these equal the distinct meetings in
  `topic_transcript_link`, the same counts `/api/topics/{id}/states` serves the story map.
- **AI readings for other topics:** `topic_meeting_lean` (#1126, one row per meeting and topic). The route reads it in its
  own try block: until it lands, every reading is null and rules (a) and (b) fall through, with no code change needed after.
- The route still returns state populations, but the picker no longer uses them (see above).
- Each optional read (population, speakers, lean) is wrapped on its own; a missing table or column gives null, never 0.

## Topics

Strip card to caption key: Data centers `data-centers`; Short-term rentals `short-term-rentals`; Flock and license plate
readers `license-plate-readers` (one curated topic, 100004, so one tile since #1133; `flock` stays an alias); Guns `guns`; Pickleball `pickleball`; Bike lanes `bike-lanes` (the curated topic
from #1131; until it has meetings the tile keeps its blurb. It no longer borrows the CivicSearch "Bicycle transportation"
count, #1133); Starting a nonprofit and Insurance shopping are guides with no meeting
record, so they always ask their question and the tile keeps its blurb. Insurance is not linked to the CivicSearch topic
"Insurance discussions": a meeting about insurance is not evidence about shopping for it, so the guide does not borrow that count.

National titles on 26 Nov 2026 (local warehouse):

| Topic | Title | Basis |
|-------|-------|-------|
| Data centers | America hates data centers. | 283 confident public-against meetings (AI reading); 29 counted speakers, 18 against, 3 for |
| Short-term rentals | California took up short-term rentals in 570 meetings, more than any other state. | next North Carolina, 317 |
| Flock and license plate readers | California weighed Flock and license plate readers in 228 meetings, more than twice any other state. | next Washington, 105 |
| Guns | California and North Carolina took up guns most: 659 and 585 meetings. | ratio 1.13, a near tie; next Ohio, 399 |
| Pickleball | California brought up pickleball in 446 meetings, more than any other state. | next North Carolina, 292 |
| Water fluoridation | America took up water fluoridation in 526 meetings. | top states tied at 45, under the 50-meeting floor |
| Starting a nonprofit, Insurance | the question | guides with no meeting record |
| Bike lanes | none yet | the curated topic (#1131) has no meetings linked, so the tile keeps its blurb |

Once `topic_meeting_lean` (#1126) reaches `public`, (a) and (b) can lead for other topics (gold on 26 Nov 2026 held 34
confident public-against meetings for Flock and license plate readers, under the national floor of 50).

## The "i" after a headline (#2597)

A small "i" sits right after a story's headline (the home cards, the story pages' title). One tap shows how the headline's number was calculated, and Escape or a tap outside closes it. For a rising headline (`state_rising`) the caption carries a `method`: the topic's meetings and recorded meetings in each year with their shares, the first share divided by the second, and the rounded result the headline states ("so up 6.5 times", or "so up 80%" under 2x), plus the note that shares of recorded meetings are compared so more recordings don't count as growth. A caption without a `method` shows its whole basis (lead and rest) instead. "How we counted" stays.

The explanation shows as bullets, one sentence each (#3060). `howCalculatedLines()` splits it at a sentence end, and
never at an abbreviation, an initial or a decimal ("St. Louis", "U.S.", "1.5"); a one-sentence explanation stays plain
text. The popover is drawn at the top of the page (a portal) with fixed coordinates taken from the "i", so no part of
the page can cover it. It opens below the "i", or above when there is no room below, stays inside the window, and
follows the "i" on scroll and resize.

### The topic's phrases (#1776)

A curated topic counts a meeting when its transcript uses one of the topic's phrases (`civicsearch_topic.keyword_stats`,
matched by `int_topic_phrase`, one hit links it). So the count is a count of exact phrases: a meeting about a dangerous
crossing that never says "pedestrian safety" isn't counted. The "i" says so and lists them: "A meeting counts when its
transcript uses one of these phrases: “traffic safety”, “speed limit” … or “vision zero”." The sentence goes in the
volume, state-ranking and rising captions, before the coverage sentence. `GET /api/topics/{topic}/caption-facts` sends
the list as `phrases`. It is null for data centers, which count `data_center_meeting_mention` instead, for CivicSearch
themes and for an older API, and then the "i" keeps its general wording ("transcripts that name it"). Which phrases a
topic should have is an editorial choice: each added phrase finds more meetings and more false matches.
