---
title: Meeting reading tables
description: The Claude Pass 2 meeting reads in the warehouse, how to load them and what each table holds (#3076).
sidebar_label: Meeting reading tables
---

# Meeting reading tables (#3076)

Pass 2 (`python -m llm.gemini.audio_extract analyze`, #3042; its sides are re-read by `python -m llm.claude.meeting_pass2 sides`, #3255) reads a stored transcript on Claude and writes
`data/cache/gemini_audio/<video_id>/pass2-v<n>-<stamp>-report.json`. These tables put those reads in the warehouse so the
home maps and topic pages can use them. Plan: [topic sentiment and diarization](topic-sentiment-diarization-plan.md)
section 7.

The cheap text read of every other meeting (summary, decisions, topics, and up to two for and two against statements per
question, on Claude Haiku from the transcripts we already hold) is the [meeting digest](meeting-digest.md) (#3556).

## Load

```bash
python -m llm.claude.load_pass2 --dry-run          # count only
python -m llm.claude.load_pass2                    # dev target: OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV; --database-url overrides
python -m llm.claude.load_pass2 --dir <cache dir> --include-failed
```

It only loads: reports whose code checks passed (all of them with `--include-failed`) and the transcript turns, numbered
T1, T2 ... exactly as Pass 2 numbered them. A rerun upserts onto the same keys. Names stay whole in bronze; privacy is
applied in dbt where data is served. Then build only the new models:

```bash
cd dbt_project && dbt build --profiles-dir . --select stg_meeting_pass2 stg_meeting_pass2_turn meeting_reading meeting_reading_vote meeting_reading_side meeting_reading_turn topic_place_reading
```

## Sides in windows and the recall check (#3255)

One call over a long hearing listed only some of the residents who spoke: on video `u2u5LVKGJPk` (1,689 turns, 99k
prompt tokens) 39 residents spoke on data centers and the reply had 6 sides, with nothing dropped by the quote check.
`meeting_pass2.py` therefore has a sides pass that reads only the sides, again, from the stored Pass 1 transcript:

```bash
python -m llm.claude.meeting_pass2 sides --video-id <id> --from-stored --cap-usd 1.00
```

- **Windows.** The turns are split in order at turn boundaries into windows of about 20k tokens
  (`WINDOW_TOKENS`, estimated at 2.5 characters a token; a turn is never cut). Each window is one call. The
  sub-question list and the rules are the same bytes in every call, sent as the cached system prefix, so the first
  window writes the cache and the rest read it.
- **One entry per speaker and sub-question.** The prompt asks for every speaker in the window who speaks to a
  sub-question: for, against, asked_question, no_side or unclear. Entries from all windows are quote-checked once
  together (so a flag raised in one window covers the same speaker in the others), then merged: a speaker read in
  several windows keeps the clearest entry (for, against, asked_question over unclear over no_side).
- **Recall check.** `topic_speakers` is the number of speakers with role `public` whose turns mention a keyword of a
  Tier 1 topic (`keywords` in `dbt_project/seeds/curated_topics.csv`). `side_speakers` is how many of them have any
  side entry. `sides_recall` is their ratio (1.0 when no resident mentions a keyword); `sides_missing` lists the rest.
  Speaker labels are per transcript slice, so someone who returns in another slice counts twice.
- **Fails below 80%.** A read under `MIN_SIDES_RECALL` (0.8), with a window that could not be read, or with more than a
  fifth of the quoted sides failing the quote check, fails its checks and is read again once on Sonnet (the failed-check
  route; `--no-escalate` turns that off). A failed report is not loaded.
- **Kept when short only on recall but better (#3266).** After the Sonnet re-read, a read whose only problem is recall
  under 80% still passes when it gives more residents a side (for, against or asked_question) than the read it replaces.
  Every side in it passed the quote check, so loading it adds checked quotes and loses none. The report sets
  `recall_short: true` and says why in `notes`. Any other problem still fails it. `python -m llm.claude.meeting_pass2
  keep-short --video-id <id>` applies the same rule to a stored report with no model call. On the first run (10 AL
  meetings, 2026-12-11) it kept u2u5LVKGJPk (5 → 37 residents), AqiDrz7i1Mg (3 → 14) and 2NdCe_zpqJU (2 → 3), and left
  eNWbpVhnGDk on its older read (8 against 7).
- **Report.** The sides pass writes `pass2-v3-<stamp>-report.json` (`pass2-v2` before #3346) keeps `summary`, `meeting`, `items`, `votes`, `outcomes` and
  `missed_items_audit` from the newest earlier report (`sides_from` names it) and replaces `sides_kept` and
  `sides_dropped`. Flags from both reads are kept. It adds `sides_recall`, `topic_speakers`, `side_speakers`,
  `sides_windows`, and `prompt_version` is `pass2-v3`. `cost_usd` is this pass only. Items, votes and the summary are
  not read again.
- **Reason words (pass2-v4, #3581).** Since 15 December 2026 the sides pass writes `pass2-v4-<stamp>-report.json`.
  The prompt asks for a quote that gives the speaker's reason, not only their position, and for an optional
  `reason_words` per side: 5 to 30 consecutive words, exactly as said in the same turn, or null when the speaker gave no
  reason. Code keeps `reason_words` only on a for, against or asked_question side whose turn holds those words whole and
  in order; anything else becomes null with `reason_words_dropped` saying why, and the side itself stays. Reports from
  `pass2-v3` and earlier have no `reason_words` and load as before. The prompt names no reason codes, so a change to the
  side-reasons list never means reading a meeting again. Bronze keeps the field inside `report`, and
  `meeting_reading_side` reads it from `sides_kept` (16 December 2026): `reason_words` is gold only, like `quote`, and
  `reason_words_served` is the copy the public view serves. It is served only when the reason words appear inside
  `quote_served`, so they pass the same name filter as the quote and never show a word the served quote does not;
  otherwise it is null and the side and its quote are unchanged. `assert_meeting_reading_side_held_back_has_no_quote`
  fails on served reason words outside the served quote, or a raw `reason_words` column in `public`.
- **Loading.** `llm.claude.load_pass2` loads it like any report. Its key is `(video_id, prompt_version, run_at)`, so
  the v1 and v2 reports sit side by side in bronze. The marts read one report per meeting: `stg_meeting_pass2.is_latest_passed` is the newest passed report for a `video_id` across prompt versions (#3260), so the v2 sides read replaces the v1 read and a meeting is never counted twice (a failed newer report does not win).

## Tables

| Table | Grain | Primary key |
| --- | --- | --- |
| `bronze.bronze_meeting_pass2` | one report | `(video_id, prompt_version, run_at)` |
| `bronze.bronze_meeting_pass2_turn` | one transcript turn | `(video_id, transcript_id, turn_id)` |
| `meeting_reading` | newest passed read of a meeting, any prompt version (one row per meeting, #3260) | `(video_id, prompt_version)`; `video_id` is unique |
| `meeting_reading_vote` | an item the body voted on | `(video_id, item_id)` |
| `meeting_reading_side` | a speaker's side on a sub-question | `meeting_reading_side_id` = md5(video_id, slug, turn_id, speaker_label) |
| `meeting_reading_turn` | a served turn of the speaker-turn transcript (#3090) | `(video_id, turn_id)`; FK `(video_id, prompt_version)` to `meeting_reading` |
| `topic_place_reading` | topic, sub-question (or `all`), government | `topic_place_reading_id` |
| `topic_meeting_reading` | topic, sub-question (or `all`), government, meeting (`video_id`) (#3036) | `topic_meeting_reading_id` |
| `topic_question` | a sub-question Pass 2 asks, under its topic (#3077) | `(topic_id, proposition_slug)` |

Every mart row carries `video_id` and `video_url` (the source recording) and `loaded_at` (freshness), plus `state_code`
and `state`. Foreign keys: to `meeting_reading`, `civicsearch_topic` and `jurisdictions`.

### Date windows on `/api/topics/{topic}/question-readings` (#3036)

`topic_meeting_reading` holds the per-meeting counts behind `topic_place_reading` (including Open Publica comments and
`meeting_date`, nullable when unknown; zero words and zero names). It lets
`GET /api/topics/{topic}/question-readings?state=&question=&window=quarter|year|all` count:

- `quarter` (default): meetings dated in the past 92 days.
- `year`: meetings dated in the past 366 days.
- `all`: all time via `topic_place_reading`, including meetings with no date.

The response keeps every existing field and adds `window` (the window actually served) and `since` (`YYYY-MM-DD`, or
`null` for `all`). If `topic_meeting_reading` is not published on a serving database yet, the route falls back to
`window: "all"` and `since: null` instead of labelling all-time counts as a recent window. On the home topic map, the
choice lives in `?window=` and empty recent windows widen automatically (`quarter` → `year` → `all`) with a plain note.
`assert_topic_meeting_reading_matches_place_reading` verifies that `topic_meeting_reading` sums to `topic_place_reading`
across all dates.

## Privacy and what `public` shows

- A turn Pass 2 flagged (possible minor or student, a speaker's own illness or personal case) is dropped from
  `meeting_reading_side`. Only for, against and asked-question sides are kept.
- `speaker_group` is `public`, `official` or `staff` as Pass 2 wrote it. Any other role Pass 2 writes (for example
  `speaker`) becomes `unknown`, so it is never treated as an official's voice (#3391).
- `speaker_display` is a roster official's full name only when the heard surname matches exactly one current
  `person_government` row of the meeting's own government. Otherwise "First L.", or null (a title and surname gives null).
- **Where a heard name comes from (#3459).** The name column of Gemini's Pass 1 transcript (`speaker_name_source` =
  `read` in `stg_meeting_pass2_turn`). Gemini filled it on only 157 of 499 public turns that say "my name is"
  (352 transcripts, 2026-12-13), so when it is empty on a turn that is not an official's or staff member's, the
  speaker's own words fill it (`own_words`): "my name is" or "my name's" followed by two or three capitalised words,
  across that speaker's unbroken run of turns, only when the run holds exactly one such name. It is not carried across
  a whole speaker label, because residents at one microphone often share a label. Alabama public speakers shown with a
  name went from 106 to 154 of 271. dbt test `assert_own_words_name_never_official` keeps officials and one-word names
  out of it. The name still goes through the quote filter and is served as "First L.".
- The `public` views are `meeting_reading`, `meeting_reading_vote`, `meeting_reading_side`, `meeting_reading_turn`
  (#3090) and `topic_place_reading`.
  `public.meeting_reading_side` has **no raw quote**. It serves `quote_served`, the name-filtered quote (#3085), and
  `quote_name_filter` (`kept`, `cut`, `held_back`, `official`). The raw `quote` stays in gold.
- **The name filter is an allowlist** (dbt macro `dbt_project/macros/meeting_reading_name_filter.sql`, run inside the
  `meeting_reading_side` model; officials from the `person_government` roster, heard names from
  `int_meeting_reading_heard_name`). Earlier rounds tried to recognise names by pattern, and every review found another
  shape that slipped past (surname-like place words, given names that are also months, states or directions). #3115 now
  decides the other way: a quote is served only when everything capitalised in it is provably safe, so a name nobody
  imagined cannot leak. Privacy wins over completeness: a held-back quote is a lost quote, a served name is a leak.
  - **Official and staff** speakers: contact details removed, and a resident the chair called by name is cut to
    "First L.". Since #3162 the same allowlist runs over the quote too, with the meeting's roster names
    (`person_government`) and the names heard on official and staff turns added, so a resident's full name the transcript
    never heard as a speaker name ("Thank you, [full name], for coming") is no longer served. A quote that passes is
    `official`; one that does not is `held_back` with `quote_served` null.
  - **Everyone else**: email, phone and street addresses are removed, then the quote is `kept` only if every capitalised
    word is safe. Safe means: (a) the word "I" and its contractions; (b) a word that opens a sentence (or the quote)
    and is followed by a lower-case word (not a comma or a capital); (c) a word on the allowlist, built in SQL from our
    own data: the names of governments in the meeting's state (`jurisdictions` rows with `is_government`, not census county
    divisions or other places, #3162), every US state name, the words of the
    meeting's body and place, and the short civic list `mr_civic_words()` in the macro file (City, County, Council,
    Planning, Zoning, Mayor, Chairman, Police, Data, Center, Amazon, Google, Meta, Microsoft, Flock, Airbnb ... and a few
    discourse words such as Yes, Thank, We; since #3090 also spoken replies and floor words such as Yeah, Aye, Second,
    Sure, Motion, President, Councilor, which the speaker-turn transcript is full of); (d) a run of capitalised words needs EVERY word on the allowlist and a LOCAL proof that it is a place or
    body (#3162). Dashes (including en and em), digits, brackets, slashes, ampersands and quotation marks end a run, like
    a comma. Then either the whole run is a government or state name of the state, a phrase in `mr_civic_phrases()`
    ("Alabama Power") or sits inside the meeting's body text; or it holds a proof word from `mr_run_proof_words()` and
    the words left once the civic words are taken out are together one whole government name or sit inside the body text
    ("Tuscaloosa City Council" leaves "tuscaloosa", a government, and passes; "Margaret Allen District" leaves "margaret
    allen" and is held back). A street-type proof word (`mr_street_proof_words()`: Street, Road, Avenue ...) never clears
    a leftover word, so "Margaret Street" is held back. Titles (Mayor, Chairman) prove nothing. "Jane Montgomery" fails
    (Jane), and so does "Virginia Washington" (two state names, no proof).
  - **Dates, times and caption tags (#3187).** Month words (April, May, June ...) are never on the allowlist, because
    they are also given names. The check takes out only what is provably a date, a time or a tag, and every other word
    is checked as before:
    - a bracketed or parenthesised caption tag made only of sound and caption words (`mr_caption_tag_words()`:
      "[Music]", "(Applause)", "[Laughter]", "[inaudible]", "[Speaking Spanish]") is taken out of the check. A tag that
      opens the text is dropped, so "[Music] Welcome everyone." reads as "Welcome everyone.". A tag anywhere else becomes
      a hidden mark that does not split a run, so "Jane [Applause] Doe" is still one run and held back, and that is not a
      lower-case word, so "Jane (Inaudible) said" is still held back (Jane is no sentence opener). Words that are also
      surnames (Cross, Talk, End, Sound ...) are not tag words, so "Jane [Cross] said" is held back, and a bracket with
      any other word in it ("[Randall Pruitt]") is checked like the rest. Dropping a tag that opens the text lets a lone
      word after it open the quote ("[Music] Pruitt said it." is served): the same known lone-opener gap as below
      (#3116), never a full name;
    - a month is a date when a day number, ordinal or year follows it ("April 28th", "May 5", "April 2026", "May first"),
      or a weekday stands right before it and only punctuation or the end follows ("Tuesday, April."), and nothing before it can
      be a first name it completes: the quote opens with it, or the token before is a lower-case word, a mark other than
      a sentence end, a sentence end not after a title, a weekday, or a date lead word from `mr_date_lead_words()` ("On
      May 5th", "Since June 1st"). "April Jones said", "Thank you, May Smith", "Florence May 5 times", "Mrs. May 5" and
      "On Friday May Washington spoke" stay held back;
    - AM or PM right after a digit, before no capitalised word but a weekday ("9:41 AM"; "9:41 A.M." is read as "9:41
      AM"), and a capitalised ordinal suffix after a digit ("28TH").
    A date month, a time or a suffix taken out ends a run like a comma, so a capitalised word next to it must pass on its
    own. Weekdays were already on the civic list.
  - **Name chains and the other shapes that passed (#3191).** A word that is safe alone is no longer safe next to another
    name word across a mark. A chain links capitalised words (a word in a one-word run, or in a run that failed) with
    nothing between them but marks (comma, quote, dash, bracket, slash, colon, ellipsis, a caption tag), a name particle
    (`mr_name_particle_words()`: de, van, do, ter ...), the dot of an initial or a title, the "I" of an initial ("Henry I.
    Pruitt", "Henry I Walker"), or a sentence end next to a one-word sentence ("Thank you. Henry. Walker is my last name."). A chain with two
    or more name words (anything but a civic word that is never a name; a roster or heard official name in official
    text; a roster name counts once the chain holds one other name word) fails: "Lee, Henry", 'Henry "Lee" Walker',
    "Henry - Walker", "Henry… Walker" and "Maria de Jackson" are no longer served. Also:
    - a word after the dot of a title or an initial other than I does not open a sentence ("Henry B. Lee and");
    - a hyphenated word with two capitalised name parts ("Smith-Jones", "Henry-Walker") is a name unless it is a whole
      government name of the state or sits in the meeting's own place text;
    - a run proven only because it is a whole government name needs a place word (`mr_place_name_words()`: New, North,
      Lake, Springs ...) or must be the meeting's own place, so "Phil Campbell" (an Alabama town) is read as a name;
    - a proof word clears the leftover words only when the run ends on a civic word (or holds a place word): "Tuscaloosa
      City Council" is a body, "County Commissioner Phil Campbell" and "Board Member Susan Moore" are a title and a
      name. A name-like proof word (Parish, Town, Village) proves no leftover word ("Marion Parish");
    - a run of civic words alone passes with at most one civic word that is also a name (`mr_name_like_civic_words()`:
      Power, Street, Parish, Good, Don, Meta ...), so "Good Evening Mayor" passes and "Don Street" does not.
    A text is held back whole when the filter can't tell which words are the name: it is all capitals and something is
    flagged; it has the lower-case pronoun "i" (casing is not to be trusted, so a lower-case name would pass; a stutter
    "i-" or a zone "i3" does not count); it uses small-capital, modifier, circled or full-width letters; or "my name
    is", "name was", "name's" (also with his, her, your, first, last, full, or at the start) is followed, past any
    punctuation or a title, by a lower-case word that is not a common one, or by a capitalised word and then such a
    word ("My name is Henry walker"). A text with no capital at all is not held: turns and quotes often start
    mid-sentence ("in the city."), and holding them cost 1,865 served turns in a trial.
  - Otherwise `quote_served` is null and `quote_name_filter` is `held_back` (the side is still counted). **Quotes are held
    back whole, not redacted (decision, 2026-12-11, #3191).** A quote is the evidence for a side on the map's quote
    card, a sentence or two long, shown without the turns around it. A "[name]" there can change what the quote says
    ("I agree with [name]", "[name] is right") and the reader can't check it on the card. A held quote costs little: the
    side is still counted and another quote of the same area takes its card. The speaker-turn transcript redacts instead
    (below), where the words around the mask are in view.
  - `cut` remains only for a quote where a name the transcript heard was first shortened to "First L."; the shortening is
    optional and is never the guard (what is left must still pass the allowlist).
  - Known gaps, by design of the rule: a lone capitalised word that opens a sentence before a lower-case word is served
    ("Pruitt said it was fine", "O'Neal said it best"), a lone surname after a title is served when it is on the allowlist
    ("Mrs. Madison said"), a lone allowlisted word is served even if it is also a given name (a state, county or
    town name such as "Georgia" or "Marion"), a lower-case name inside a cased text is not caught, and a full name split
    by an ordinary sentence end ("My name is Henry. Pruitt is my last name."), a digit or an ordinary lower-case word
    ("Henry of Walker") passes, and so does a lower-case name after "I am" or "this is". None of these is a full name
    in one run or chain. Held-back cost:
    place names outside the state's governments and the civic list ("First Baptist Church", "Central Park") hold a
    quote back. Measured on 1,321 sides (275 meetings, 18 December 2026, #3116): 679 kept, 486 official, 1 cut and
    155 held back (11.7% of all sides, 18.6% of non-official ones). Most held quotes hold a real name or a place outside
    the allowlist; the words that held the most harmless ones were topic acronyms (STR, ALPR, LPR, LNG, TIF, DOJ, ALDOT,
    AWS, QTS, SSP), a few civic nouns (moratorium, property, community) and openers before a comma ("Respectfully, ...").
    Those are now on `mr_civic_words()`, which brings held back to 121 (9.2%). The rest (place names such as
    Springbrook or Brierfield, and given names and surnames) stay held: a place word that is also a surname is never
    added.
  Flagged sides never reach it. Tests: `assert_meeting_reading_name_filter_fixtures` (every leak shape the reviews of #3115 found,
  the run-proof and separator probes of #3162, official-quote cases, plus plain civic quotes that must stay kept; since
  #3191 also the 52 probe strings of the #3164 review and the redaction cases, each with the exact text the transcript
  serves; the strings live in the test, never served, and run against the real Alabama allowlist), `assert_meeting_reading_side_no_heard_private_name`,
  `assert_meeting_reading_side_held_back_has_no_quote`.
- They are classified `NON_SERVING` for Neon and Lakebase: nothing is published until the owner decides.

## The speaker-turn transcript (#3090)

`meeting_reading_turn` is the transcript the meeting page shows under the summary
([meeting page](./meeting-headline-links.md#the-speaker-turn-transcript-3090-part-2)). Grain: one row per `(video_id,
turn_id)`, from the transcript the meeting's latest passed read used. Columns: `turn_id`, `video_id`, `prompt_version`,
`transcript_id`, `turn_no`, `start_seconds`, `end_seconds` (the next turn's start in the whole transcript; null for the
last), `speaker_label` (the transcript's own speaker id, no name), `speaker_role` (`official`, `staff`, `public`, or
`unknown` for any other role Pass 2 wrote), `speaker_display`, `speaker_roster_confirmed`, `text`, `text_filter`,
`jurisdiction_id`, `state_code`, `state`, `video_url`, `loaded_at`. PK `(video_id, turn_id)`; FK `(video_id,
prompt_version)` to `meeting_reading` (the issue named `video_id` alone, but `meeting_reading`'s key is the pair, so a
one-column FK can't be declared in Postgres) and `jurisdiction_id` to `jurisdictions`. The raw turn text and the heard
name are not in the model at all; they stay in bronze.

Privacy, in this order (helpers in `dbt_project/macros/meeting_reading_turn_filter.sql`, shared with the fixture test):

1. **Left out, no row:** a turn Pass 2 flagged (possible minor, student, a speaker's own illness or personal case); the
   rest of the same speaker's unbroken run of turns around it (one person's words are split into sentence turns); every
   turn of a speaker who is not official or staff and was flagged on any turn (as `meeting_reading_side` drops a flagged
   speaker's sides); every turn of a speaker Pass 2 gave the role `student` on any turn.
2. **`speaker_display`:** the same rule as `meeting_reading_side`: an official's roster name only when it is confirmed,
   else "First L.", else null.
3. **`text`:** the quote name filter above, per turn, but it **redacts instead of holding back (#3191)**. Every word
   the scan flags (each word of a failed run except the civic words that are never a name, and every name word of a
   name chain) is replaced by `[name]`, everywhere that spelling appears in the turn, with a possessive; masks next to
   each other become one ("My name is Randall Pruitt and I oppose it." serves "My name is [name] and I oppose it.";
   "Councilman Randall Pruitt" serves "Councilman [name]"). The redacted text is then checked again with the same
   allowlist (the mask reads like a caption tag, so it never splits a run or opens a sentence), so a served turn passes
   the same check a kept turn passes. `text_filter` is `redacted` when any word was replaced (any role), else `official`
   (official or staff), `cut` or `kept`. The turn is held back whole (`text` null, `held_back`) only when the scan holds
   it (all capitals, a lower-case "i", "my name is" before a lower-case word, lookalike letters), when the re-check
   fails, or when the turn has no text. Official and staff turns may also hold the roster and heard official names.
   `GET /api/meeting/{id}/turns` keeps its shape: `text` carries the mask, and the meeting page shows it as written.
   **Places and businesses are shown (#3357; owner, 2026-12-12; decided 2026-12-15).** A place, business or project name
   the free mention extractor (`llm.mentions.extract`, #3264) found in a turn is set aside whole before the name scan
   reads that turn, and put back after it. So "the hotel at Northport Shore" is served, not "the hotel at [name]".
   `int_meeting_reading_turn_phrase` (one row per turn) decides which phrases count:
   - whole phrases, in the turn that says them, never their single words: beside "Johnson Park", "my neighbor Johnson"
     is still masked. A phrase next to another capitalised word ("Bob Johnson Park"), or after "my name is" or "my
     neighbor", is not set aside either;
   - rule and gazetteer finds only. An NER guess never counts, because NER can take a person for a place;
   - a road counts only when an official or staff member said it, so a resident's own street stays masked. A resident's
     church, school, college, hospital or clinic stays masked too, and so does any name right after a number, which is
     how a home address is said ("9999 Fox Run Trail");
   - a phrase that can be a person is left out: one with a given name before its last word ("Susan Park"; given names
     come from `person_government`), one that overlaps a person the meeting mentions, or one with a word of any
     speaker's heard name.

   Tests: the unit test `turn_phrase_frees_places_never_people`, `assert_meeting_reading_turn_phrase_fixtures`, and
   `assert_meeting_reading_turn_keeps_place_names` on the owner's test meeting, mLiEsTJmmFQ.

### Residents who give an address (#4085)

Owner, 2026-12-16: a check after the read flags a speaker who gives an address, so residents are tracked better. "I live
in District 2" doesn't count. `int_meeting_turn_gave_address` (one row per turn of such a speaker) does it in SQL, with no
model call:

- **Counts:** "I live at 9999 Fox Run Trail", "resident of 9999 ...", or a name followed by an address.
- **Doesn't count:** a district, town or neighbourhood, a street with no number, a property on the agenda, or an address
  given for a business (a firm, a suite, "on behalf of").
- **Role:** a speaker the read called official, staff or unknown becomes `public`, unless they give a title or public job,
  or have a surname on the government's current roster.
- **How far it reaches:** that person's stretch at the microphone, never the whole voice label, because a resident often
  shares the chair's label. It ends after 5 minutes or when the chair is heard again.
- **Where it's used:** `meeting_reading_side.speaker_group` (so their side counts as a resident's),
  `meeting_reading_turn.speaker_role` (so their words get the stricter name rules) and the heard-name list.
  `meeting_reading_side.speaker_gave_address` is in gold only. It is a floor: false means no address was caught.
- **Privacy:** only the fact is kept, never the address.

On 2026-12-16 it marked 484 voice labels already called public, and moved 37 others to public (28 called official, 3
staff, 6 unknown). All 37 were read by hand. It confirmed 136 of 751 resident sides and added 3. OpenPublica transcripts
get a similar rule when they're read (`llm.openpublica.turns.apply_role_rules`).

Counts on the local warehouse, 2026-12-11 (271 meetings read): 154,829 turns in bronze; 5,462 left out (flagged, student,
or a flagged speaker's); 149,367 served rows, of which 112,468 serve text and 36,899 are held back. Held back is
conservative by design. Until #3187 "[Music]", "Today is Tuesday, April 28th." and "The time is now 9:41 AM." were held
back too, because April and AM were read as possible names; the date, time and tag exceptions above now serve them (counts
below).

Since #3191 (local warehouse, 2026-12-11, the same 149,367 rows): turns held back whole fell from 35,993 (24.1%) to
234 (0.2%); 35,694 turns (23.9%) are served with "[name]" in place of the doubtful words and 113,439 are served
unchanged. By role, held back whole before and after: official 24,950 to 124, staff 5,309 to 39, public 5,431 to 67,
unknown 303 to 4. 491 turns that were served before are now redacted (the name chains, title and hyphen rules above).
The map quotes in `meeting_reading_side`, which keep whole-quote holding, went from 41 to 42 held back of 313.

A known gap of the allowlist rule carries over (#3116): a lone capitalised word that opens a turn before a lower-case word
is served ("Pruitt told me it was fine."). Turns are sentence-sized, so this shape is more common here than in quotes; a
full name is still held back.

Build under the temp limit (#3229): the warehouse caps temp files at 5 GB (`temp_file_limit`, set on purpose for the
C: disk). With the turn CTEs inlined, Postgres hashed every turn together with its meeting's word arrays (the allowlist,
roster and heard words, tens of kB a row), which wrote past 5 GB at 175,161 turns. The `cut` CTE is now `materialized`,
so the turns are fixed before the arrays join in, and the redaction reads each meeting's arrays from its one row. The
filter macros and their order are unchanged; on a 30-meeting sample temp written fell from 352 MB to 42 MB. On the local
warehouse, 2026-12-11, it built 169,132 rows from 175,161 turns in 387 s, and on the 149,367 rows the old build served
every column (role, `speaker_display`, `text_filter`, `text`) came out byte for byte the same when run on the same places.

Tests: `assert_meeting_reading_turn_filter_fixtures` (resident, official, odd-role and reply fixtures against the real
Alabama allowlist; the strings live only in the test), `assert_meeting_reading_turn_excludes_flagged`,
`assert_meeting_reading_turn_no_heard_private_name`, `assert_meeting_reading_turn_held_back_has_no_text` (no raw text
column in gold or public).

Since #6078, `meeting_reading_turn` is incremental (`merge` on `(video_id, turn_id)`), driven by a clock-free MD5 input
fingerprint in `int_meeting_reading_turn_input` and `gold.meeting_reading_turn_scan` (mirroring
`meeting_passage_speaker`). The fingerprint hashes report version/flags, turn text/names/labels, `meeting_reading`
metadata, `int_meeting_turn_gave_address`, `int_meeting_reading_turn_phrase`, `int_meeting_reading_heard_name`, current
`person_government` roster names, and state government allowlist names. Before inserting changed rows, a pre-hook
deletes stale/changed recordings (including re-reads that now yield 0 served turns) after removing their referencing
rows in `meeting_reading_mention` and `meeting_speaker_capacity` so inbound foreign keys remain valid. Run
`dbt run --select meeting_reading_turn+` (or rebuild `meeting_reading_mention` and `meeting_speaker_capacity` right
after) because deleting changed videos from those child tables leaves them absent until rebuilt. To force a full
re-redaction after macro/filter changes, bump the version literal in `int_meeting_reading_turn_input` or pass
`--vars '{full_run: true}'`.

## One speaker label per person across slices (#3396)

Pass 1 transcribes a meeting in 30-minute slices, and each slice labels its own speakers (`s1:S1`, `s3:S3`). The same
person can therefore get two labels, as the Northport council president did in j4_vXWmIF2o. `llm.gemini.speaker_stitch`
maps slice labels to meeting-wide labels `S1`, `S2`, … **from text cues only**:

- **Same name:** the name heard for the speaker (a self-introduction, the chair calling on them, a roll call), with
  titles such as "Mayor" or "Council President" removed. Surnames must match. First names must match when both
  labels have one.
- **Same side of the dais:** an official or staff name never merges with the same name heard from a member of the
  public.
- **Never within one slice:** two labels from the same slice stay two people, because Gemini already told those
  voices apart.
- **Never when it's ambiguous:** a bare "Smith" stays its own speaker when two different Smiths came earlier.
- **Never without a name:** an unnamed speaker stays its own speaker.
- **A name has to be enough to prove it:** a full name (a first name and a surname longer than an initial) proves who
  it is. A bare surname proves it only for officials and staff, whom the chair calls by surname. A resident's
  "First L." or a bare first name ("thank you, Jane") never merges anyone, because two residents can share it.
  Accented names are compared whole ("José Núñez" is not "José Báez").
- **The map never stops a run:** if the map can't be written, the run logs a warning and still records its usage and
  result.

The map goes beside the turn file as `transcribe-<stamp>.speakers.json`:
`{"version": 1, "labels": {"s1:S1": "S1", "s3:S3": "S1"}}`. `transcribe` and `restitch` write it, and
`python -m llm.gemini.speaker_stitch <turn file> --write` makes one for an older run. The turn file keeps its five
columns, and `speaker_label` stays the slice-local label for audit.

**No biometrics.** Nothing in the stitch reads audio. No voice embedding, voiceprint or audio fingerprint of anyone is
made or stored in any table or cache file. Residents are matched only within one meeting and only by the name the
record shows. Officials are linked across meetings by the roster match (`speaker_roster_confirmed`), never by voice
(AGENTS.md "Privacy and data ethics").

**Earlier speakers in each slice's prompt.** From the second slice on, `transcribe` adds the speakers already heard
to the slice's Pass 1 prompt, as text: one row per slice label with its role, the name heard (`-` if none) and the first
12 words of its last turn (`speaker_stitch.earlier_speakers`), for at most the 30 who spoke most recently. Gemini keeps
its own `S1`, `S2` labels for the clip, but gives a listed person's role and name when it is clearly the same person, so
the stitch above can join the labels. It treats an unsure voice as new. The batch (`llm.gemini.audio_batch`) sends every
slice at once, so its prompts carry no list. The prompt's version is `transcribe-v2` (`TRANSCRIBE_PROMPT_VERSION`), and
each run's result JSON records it as `transcribe_prompt_version`. A slice whose reply is already saved is reused as it
was read.

**Into the tables (2026-12-16).** `python -m llm.claude.load_pass2` works out each transcript's speaker map
from its text (the same `speaker_stitch` code, no AI call) and loads the meeting label of every turn into
`bronze.bronze_meeting_pass2_turn.speaker_meeting_label` (the loader adds the column to an existing table). It doesn't
read the `.speakers.json` file: Pass 2 reads the caption-timed `-snapped.txt` copy, the file sits beside the original,
and older transcripts have none. On 2026-12-16 the two agreed on all 252 saved maps. dbt carries it through `stg_meeting_pass2_turn` to:

- `meeting_reading_turn.speaker_meeting_label`, next to the slice-local `speaker_label`, which stays for audit;
- `meeting_reading_side.speaker_meeting_label`, taken from the side's turn only when the side names the same slice
  speaker as the turn;
- the speaker counts in `topic_place_reading` (`speakers_public_for` and the rest) and `topic_question_contest`
  (`public_for`, `public_against`), which count `coalesce(speaker_meeting_label, speaker_label)`: one person who spoke
  in two slices counts once, and a turn without a label counts as before.

Order on the owner's machine: run `load_pass2` once (it adds the column), then rebuild these models. No voice data is
read or stored at any step.

**Still to come on #3396:**
- `int_topic_place_reason_speaker` and `topic_place_reason`/`topic_place_reason_person` still key a speaker on the
  slice label (changing their grain needs its own check);
- check j4_vXWmIF2o;
- add the review rubric line.

## Place and coverage

`meeting_reading.jurisdiction_id` comes from the first of these sources that knows the meeting (#3229):

1. `meeting_video_jurisdiction`, the YouTube channel attribution (the one `topic_place_meeting`, the county map, uses);
2. `meeting_openpublica`, for a meeting read from its OpenPublica recording (`openpublica:<id>`, #3217);
3. the place the topic maps count the meeting under: its `topic_transcript_link` `state_code` and `jurisdiction_name`
   (the `event_documents` place: the golden event, else the YouTube catalog, else LocalView's own record). It is used
   only when exactly one government in that state has that name (else exactly one jurisdiction of any kind), so the
   meeting lands on the government the maps name and never on a guess.

Source 3 places the meetings that came from LocalView and have no channel attribution. On 2026-12-11 it placed all 89
read Alabama meetings that had no government (28 of them new in the #3206 run); for every one whose source carries a
GEOID (LocalView `st_fips`, or the YouTube catalog's `<type>_<geoid>` id), that GEOID is the chosen government's.
`int_events_localview`'s own place resolution is not used. It filed Alabama's Jackson County (GEOID 01071) under the
city of Jackson until #3232 (2026-12-12): its place lookup is keyed on the name and prefers a city, so it now resolves a
meeting LocalView types `county` by its 5-digit county GEOID (`st_fips`) first. A county-typed meeting whose `st_fips` is
a 7-digit place code checks `localview_county_override` next (#3337, 2026-12-15: 55 reviewed places where the town is the
county seat or channel host, e.g. Kootenai ID, Freedom OK -> Alfalfa County, Clearlake CA -> Lake County); unlisted
7-digit places keep the place match (towns such as Hope Mills and Matthews, North Carolina, or mixed-jurisdiction places).
The test `assert_localview_county_attribution` checks both rules. Some of these recordings are another state's meeting that the topic maps already count in Alabama
(Montgomery County, Indiana and Jackson County, Michigan channels, #3008); they follow the maps and will move when #3008
fixes the attribution. The test `assert_meeting_reading_placed_where_topic_maps_are` (warn) checks that every read
meeting with a topic link has a government, in the state the maps count it in, and that a meeting the county map draws
(`topic_place_meeting`'s rule) is on the same government.

The map place is keyed as `topic_place_meeting` keys the topic maps: `jurisdiction_id`, with `geoid`, `county_name`,
`latitude` and `longitude`. A county has its geoid; a city is placed in its county on the map by point in polygon. A
read meeting with no government is left out of `topic_place_reading`.

`meetings_read` counts the meetings read at the place that are ON the topic (#3157): a read meeting that
`topic_transcript_link` ties to the topic, or whose Pass 2 reading found a side or a vote on it (so a meeting the keyword
linker missed still counts). It is not every meeting read at the government. `meetings_discussed` is
`topic_place_meeting.meetings` plus the read meetings only Pass 2 found, and never less than `meetings_read`; a dbt test
(`topic_place_reading_meetings_read_lte_found`) asserts `meetings_read <= meetings_discussed` on every row;
`recorded_meetings` is all recorded meetings there; `meets_floor` is 20 recorded and 3 discussed. The counts belong to one
load and are not a period: do not rank or compare them as raw counts (CLAUDE.md, "Trends Are Shares").
Votes are on the `all` row only. Where an item has two votes, the earlier one is kept.

Rows exist only for topics Pass 2 asks questions about (`topic_question`). A vote on an item of any other topic is
dropped from `topic_place_reading`, so it can't make a row whose `meetings_read` reads as measured when nothing was
asked: before #3167, 12 votes under Local taxation (no questions) made 4 `all` rows in Alabama. A dbt `relationships`
test asserts every `topic_id` is in `topic_question.topic_id`. The votes stay in `meeting_reading_vote`.

## Does the place and date heard fit the record? (#3345)

A read writes down the public body, the place and, from `pass2-v5` (Claude) and `audio-v3` (Gemini) on, the date said in
the meeting. `meeting_metadata_check` compares them with the government and date we file the meeting under, one row per
read. It is a review list: no page shows it, and it moves nothing by itself.

| `place_check` | Meaning |
|---|---|
| `agrees` | The body or place heard is the government on file, a town in the county on file, or the county of the city on file |
| `differs` | Another place, a misheard name, or another kind of government (a city council filed under a county) |
| `not_a_place` | Only a room or building was heard ("Council Chambers") |
| `not_heard` | No place was heard |
| `not_placed` | We file the meeting under no government |

`date_check` is `agrees` within one day, `differs`, or `not_heard` when either date is missing. Every read made before
`pass2-v5` is `not_heard`, because it wasn't asked. Those reads are not paid for again to fill it.

The test `assert_meeting_metadata_reviewed_3345` fails while a `differs` row has no review. Open the recording, then:

- **We filed it wrong:** add a row to the seed `youtube_channel_attribution_override` (the channel when every video is
  that government's, else the one video) and rebuild.
- **We filed it right**, or it can't be moved there: add a row to the seed `reviewed_meeting_metadata` with the evidence.

On 2026-12-24 the first run over 610 reads led to 81 corrections. Among them: Boston, Florence (AL) and Oklahoma City
council meetings filed under another government, the York County (SC) and Beaufort County (NC) channels filed under a city
of the same name, and one Douglas County (NE) meeting filed under Omaha.

## Which topic a question belongs to (#3077)

`topic_question` lists the sub-questions Pass 2 asks for the 8 Tier 1 topics, in order: Traffic safety 5,
Access to health care 5, Homelessness and shelters 3, Jobs and workforce 3, Data centers 3, Entertainment 3, License
plate readers 2, Short-term rentals 2 (26 in all, the set in [Topic questions rule](topic-questions-rule.md), #3346). Each row also
carries `for_label` and `against_label`, the two plain side names. It is built from the seed `dbt_project/seeds/pass2_question.csv`, which
`python -m llm.claude.question_seed --write` writes from `tier1_subquestions()` in `llm.gemini.audio_extract`; the
seed's test (`packages/llm/tests/test_question_seed.py`) fails when the registry changes and the seed doesn't.

A question can carry another topic's prefix: `local-taxation.abatement` is asked under Jobs and workforce, and
`water-fluoridation.p1-fluoridate` under Access to health care. `topic_place_reading` files each side under the topic
the question is asked under (from `topic_question`), so a topic's `all` row covers every question its menu lists. Every
Tier 1 topic has `all` rows where its meetings were read, with or without a side.

## Home map endpoint (#3077)

`GET /api/topics/{topic}/question-readings?state=&question=` (`api/routes/topic_question_readings.py`) serves the home
topic map's Comments layer and its Question menu:

- `questions`: the topic's questions from `topic_question` (`slug`, `label`).
- `question`: the asked slug or `all`; with none asked, the question where the public took a side in the most meetings
  in scope (`default_reason` `most_sides`), else `all` (`no_sides`). A slug from another topic is a 422.
- `areas`: one row per county of `state` (a county government under its geoid, a city or town under the county
  `jurisdiction_county_crosswalk` gives it), or one row per state without `state`. Each has `meetings_read`,
  `meetings_found` (from `topic_place_meeting`, or `topic_place_reading.meetings_discussed` where the meetings were
  read, so read is never more than found), `public_for`, `public_against`, `public_both` (meetings), speaker counts,
  the governments read, and up to 5 served quotes from `meeting_reading_side` with `start_seconds`.
- `totals`, `unplaced` (governments with no county), `sides_comparable` (false under `all`: the questions point
  different ways, so nothing is coloured), `loaded_at`.

It never reads Jev. While the tables are only local, a serving copy without them returns `available: false`.

## Read from OpenPublica's transcript, not a second Gemini transcription (#3410)

Gemini audio is about 40% of a meeting's read cost. For an OpenPublica meeting that already has a speaker-labelled
transcript (`bronze.bronze_openpublica_transcript.raw -> 'segments'` with a `speaker` on the segments; 17,013 of 64,608
meetings), the batch can skip transcription and the caption compare and go straight to Pass 2:

```bash
python -m llm.gemini.audio_extract batch --meetings m.json --out progress.json --cap-usd 5 \
    --transcripts-from openpublica          # default is gemini; add --allow-gemini to transcribe the rest
```

- **When the existing transcript is used.** `--transcripts-from openpublica` and the meeting is `openpublica:<id>` with
  speaker segments. No Gemini call is made.
- **When Gemini is used.** `--transcripts-from gemini` (the default), or openpublica with `--allow-gemini` for a
  meeting that has no speaker segments. Without `--allow-gemini` such a meeting is left out
  (`skipped_no_openpublica_speakers`), and a YouTube meeting is never read from OpenPublica.
- **The turn file.** `python -m llm.openpublica.turns --meetings m.json --out-dir data/cache/gemini_audio` writes
  `<video_id>/turns-openpublica-<stamp>.txt` in the batch's `abs_sec | speaker | role | name | text` format.
  Consecutive segments of one speaker are one turn; labels are `op:S<n>` for the whole meeting; officials keep their
  name from `speaker_names`, everyone else is "First L.".
- **Roles.** Code rules first, then Haiku for what stays unknown.
  - Official: a name or surname in the jurisdiction's `gold.contact_official`, or flagged `is_official` in
    `bronze_openpublica_comment_speaker`; an answer of "here" to a roll call; the speaker who follows a turn ending
    in an address by title with a name ("Commissioner Rumsey") when the name is that speaker's own or a roster
    surname (a bare "Commissioner" or "Madam Chair" marks no one, and a speaker with at most 2 short turns marked only
    this way goes to Haiku); a self-introduction by title in the first 15
    minutes; the members who answer in turn when the chair asks them to introduce themselves or calls the roll.
  - Staff: a self-introduction or an address as attorney, clerk, engineer, director, manager, administrator or chief.
  - Public: a self-introduction with a residence, or the speaker a chair hands public comment to. A speaker with more
    than 12 turns is never marked public by a rule.
  - The labels left unknown go to one `claude-haiku-5-5` call per meeting (turn counts and sampled lines). It answers
    `unknown` rather than `public` unless the lines show a member of the public speaking. Its cost counts against
    `--cap-usd` (a `roles-openpublica-<stamp>-pending.json` holds it until the Pass 2 report is written).
  - A turn is capped at 90 seconds or 1,200 characters, so Pass 2 still sees item boundaries.
- **Recorded.** The progress row and the final summary carry `transcript_source`; the Pass 2 report's `prompt_version`
  is `pass2-v1+openpublica`, so a read from this transcript is its own row beside a Gemini read.
- **Known limits.** OpenPublica's own transcript can be shorter than a Gemini one (Tuscaloosa 2026-10-20: 78% of the
  characters, 6 items against 12), so a read from it can name fewer items. Members addressed only by "Mr." and a
  surname, or by a bare title, are left to Haiku. The known-answer test (#3410, PR #3411) is the reference for how close the
  role mix lands to a Gemini read.
- **Thin text falls back to Gemini (#3413, first part, 15 Dec 2026).** Before a turn file is written, the batch
  measures the OpenPublica text's words per minute: every segment's words over the span from the first segment's start
  to the last one's end (`llm.openpublica.turns.words_per_minute`). Below the floor (`MIN_WORDS_PER_MINUTE`), the
  meeting is not read from OpenPublica and no Haiku role call is made:
  - with `--allow-gemini` it is transcribed with Gemini, and its progress row says `transcript_source: gemini`,
    `fallback_reason: openpublica_text_thin`, `words_per_minute` and `min_words_per_minute`;
  - without it the row is `skipped_openpublica_text_thin`, with the same fields.
  - `--min-openpublica-wpm` sets the floor for one run (0 turns the check off).
  - **The floor is provisional: 60 words a minute.** The issue sets it at about 85% of the rate measured on meetings
    read by both sources. That measurement needs the batch cache and the warehouse and isn't done yet. Until it is, the
    floor is set low on purpose, so it catches only clearly broken text and never sends a full transcript to Gemini.
    When the both-source figures are measured, record them here and set the floor to 85% of the expected rate.
- **Text that stops partway falls back too (#3413, second part, 16 Dec 2026).** Dense text can still miss items if
  OpenPublica's captions stop partway through the meeting or start late. So the batch also compares the segments'
  span (first start to last end, `llm.openpublica.turns.coverage`) with the meeting's listed length (`minutes` in the
  batch's meeting list):
  - Under the floor (`MIN_COVERAGE`), the meeting is handled like thin text, with `fallback_reason:
    openpublica_text_short`, plus `coverage` and `min_coverage`. The status stays `skipped_openpublica_text_thin`
    without `--allow-gemini`.
  - A meeting with no listed length isn't checked. That includes an OpenPublica entry whose 60 minutes is only a
    stand-in for slicing because OpenPublica gave no duration (`minutes_known: false`). Only the span's length counts,
    not where it sits in the recording.
  - The words-a-minute check runs first, and its reason wins when both fail.
  - `--min-openpublica-coverage` sets the floor for one run (0 turns the check off), on both `audio_extract batch`
    and `llm.openpublica.turns`.
  - **The floor is provisional: 75% of the listed length.** It is set low so that a recording with a few silent
    minutes at either end is never caught. Measure the span against the listed length on the meetings read by both
    sources, then set the floor from those figures.

## How Pass 1 checks for dropouts (#3257)

Gemini Pass 1 sometimes skips minutes of speech in the middle of a 30-minute slice and still finishes `completed`
(Huntsville 2026-12-03: six stretches, about 12 minutes, the longest 367 s of residents' public comment; Birmingham
2026-04-28: 150 s of council debate). Pass 2 can only read what Pass 1 wrote, so `transcribe` now checks every finished
run against a reference transcript.

- **Reference.** The timed segments of the meeting's longest transcript in `gold.event_documents`: the YouTube captions,
  or OpenPublica's own transcript for an `openpublica:` meeting (`audio_extract.dropout_reference`). A segment with no end
  counts as speech until the next one starts, at most 10 s; a cue that is only `[Music]`, `(applause)` or `♪` is not speech. With no reference (or no warehouse), the check is skipped and
  the run report says `"dropout_check": "skipped: no reference transcript"`. `--no-dropout-check` skips it on purpose.
- **What counts as a dropout.** `find_dropouts(turn_seconds, reference, min_gap_s=60)`: reference speech is joined across
  pauses of up to 15 s, each Pass 1 turn is taken out of it (a turn covers at least 5 s, and as long as its words take at
  2 words a second, never past the next turn), and every stretch of 60 s or more that is left is a dropout. A recess, where
  the reference is silent too, is never one.
- **One retry.** Once every main slice is read, each dropout is asked for again as its own short slice (the stretch plus
  15 s each side, files tagged `dropout<start>to<end>`, speakers labelled `s101:`, `s102:` ...). Only the retry's turns
  inside the stretch are kept, merged into the transcript by time. The retry is counted against `--cap-usd` like any
  slice, and a rerun reuses a saved retry reply.
- **Report.** The run report (`transcribe-*.json`) has `dropouts_found`, `dropouts_filled` and `dropouts_left` (each a list
  of `[start, end]` seconds). A stretch still empty after its one retry keeps `complete` false and is never passed
  silently; a batch progress row carries `complete` and `dropouts_left`. A run that stops on its last main slice (the
  cap, a refused slice past the video's end) still measures its dropouts, with no retry
  (`"dropout_check": "ran without retries: ..."`), so they land in `dropouts_left`. `restitch` keeps the filled stretches
  (it reads the retry replies and the run report). The Batch API path (`llm.gemini.audio_batch`) doesn't run the check
  yet.

## Failures and cost by key tier in the Gemini meeting read (#3412)

`python -m llm.gemini.audio_extract batch` loads `.env` (the working directory's, then the main checkout's), so a
`GEMINI_API_KEY_n` and its `GEMINI_KEY_TIER_n` there are found. A key named by `--key` that is not set stops the batch
before any meeting is read (exit 2); no meeting is marked failed.

**Every Gemini failure has a class** (`llm.gemini.failures`), written to the progress row (`failure_class`), the log line
and the `llm_calls` row (`error_type`):

| Class | What it is | What the batch does |
|---|---|---|
| `free_daily_quota` | 429 naming a per-day or free-tier quota (read by `llm.gemini.keys.classify_failure`, #3127) | sets the key aside until midnight Pacific and switches to the next free key; with none left, stops with `free quota used; resumes after <time>` (exit 3), unless `--allow-paid-keys` goes on with a paid key. The meeting is not marked failed |
| `per_minute_quota` | 429 naming only a per-minute quota | waits 30 s and retries the same key, up to 4 times |
| `unavailable` | HTTP 5xx, or an interaction that ended `failed` with `UNAVAILABLE` (not billed) | retries up to 3 times, waiting 10, 30 and 90 s, then skips the meeting |
| `refused` | any other 4xx | skips the meeting |
| `no_key` | the key is not in the environment | stops the batch |
| `media` | the recording could not be downloaded, cut or uploaded | skips the meeting |

**A transcript over the Claude price tier is set aside, not a stop (#3443).** Before Pass 2 is sent, its prompt is
counted. Over 100,000 tokens, nothing is sent (the higher tier is never paid), `run_analyze` exits 4, and the batch
writes the row as `analyze_over_tier` and goes on to the next meeting; the summary lists those meetings under
`over_price_tier`. A rerun skips that row like a passed one, so the
meeting stays set aside until Pass 2 can split a long transcript. Before #3443 one such meeting stopped the whole batch
(Huntsville 2026-04-23 and Birmingham 2026-06-09 in the Alabama lookup run, 2026-12-13).

**A meeting certain to be over the tier is set aside before it is transcribed (#3409).** `run_batch` estimates the
Pass 2 prompt from the meeting's minutes at the lowest rate seen (`PASS2_TOKENS_PER_SECOND_LOW`, 6 tokens a second:
Athens, 45k tokens for 124 minutes). When even that is over 100,000 tokens (a meeting over about 277 minutes), the row
is written as `analyze_over_tier` with `over_tier_estimated: true` and `cost_usd` 0, and no transcription is paid for.
A shorter meeting that may still be over the tier (Huntsville: 103,882 tokens for 213 minutes, 8.1 a second) is
transcribed, and the counted prompt decides, as above: the estimate never skips a meeting that might fit.

**Cost is logged by tier.** A call on a key tagged `free` is billed $0 though it has a list price; a call on a paid or
untagged key, and every Claude call, is billed at list price.

- Each progress row carries `api_key_name`, `api_key_tier`, `list_usd` and `billed_usd`. `cost_usd` is kept as an alias of
  `list_usd` for old readers.
- Each `llm_calls` row (and `bronze.bronze_llm_call`, which gains `list_usd` and `billed_usd`) carries the same two
  figures, so the dollars are stored, not derived in dbt. A call with no sourced price has `null`, never a guess.
- `--cap-usd` counts **billed** dollars only: on a free key a slice's worst case adds nothing to it, and a saved Gemini
  reply is stamped with its key tier so `spent_on_disk` skips a free one. A reply saved before #3412 has no tier and
  still counts at list price.
- `--cap-free-requests` (default 500, the free tier's daily requests, `GEMINI_FREE_DAILY_REQUESTS` overrides it) bounds
  requests on free keys in one batch run; at the cap the batch stops like a used daily quota.
- The summary printed at the end of a batch has `billed_usd`, `list_usd`, `free_requests`, `failures` (by class) and
  `stopped` (the stop line, if any). `python -m llm.usage.report` shows `cost_usd` (list), `billed_usd` and
  `free_call_count` side by side.

## Free gate before the paid read (#3099)

`python -m llm.gemini.audio_extract gate --meetings <ids.json> --out <rows.json>` scores each meeting for free from the
topic links, the timed captions and the stored Jev topic screens, and writes `read` or `skip` with a reason,
`keyword_hits`, `minutes_with_hits`, `substantive_minutes` and a `priority`. `batch --gate` reads only the `read`
meetings, most substantive first, and logs the skipped ones. A substantive meeting is always read whole.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic), the
captions cannot tell a passing mention from a short agenda item: a vote on a data center item can be one phrase hit, and
7 of the 60 meetings with no content also have 1 to 4 hits. So the default skips nothing the captions show (0 of 60,
0 of 292 unread Alabama meetings). `--max-skip-hits N` loosens it; at 1 hit it skips 6 of 60 and loses 3 meetings with
sides or votes, at 2 it skips 10 and loses 4. On the 292 unread Alabama meetings (285 caption hours) the same limits skip 0, 60 (52.8 caption hours) and 118 (100.7 hours); the 60-meeting loss rate says those skips would lose real content too, so they stay off. The Jev screen only rescues toward `read`; it does not separate them.

## Haiku caption screen after the free gate (#3140)

`python -m llm.claude.topic_screen --meetings <ids.json> --out <rows.json> --cap-usd <x>` reads each meeting's stored
captions (`bronze.bronze_event_youtube_transcript.segments`, one line per about 30 seconds) once on Haiku 5.5. For each
Tier 1 topic it says whether the meeting has an agenda item, hearing, vote, public comment or sustained discussion on it,
and backs each yes with a quoted caption line and its timestamp; code checks the quote is in the captions and takes the
timestamp from where it finds it. `decision` is `read` when any topic is yes, else `skip`. It errs toward `read`: no
captions, captions too long to send, an unusable reply, or a yes whose quote is not in the captions all give `read`.

How the two screens combine: the free gate comes first and costs nothing, but it reads everything by default (a
passing mention and a one-line vote look alike in phrase hits). The Haiku screen is the one that skips. Run it on the
meetings the free gate keeps, and send only its `read` rows to `audio_extract batch`. A Haiku read costs about
a tenth of a cent to a cent and a half a meeting, against about $0.08 for a Gemini transcript. The cap is enforced like
`audio_extract`: the worst case of each call is reserved on disk and checked against `--cap-usd` before it is sent, the
spend goes to `record_llm_call`, and the instructions are a cached prefix. The cap covers the listed meetings in total:
what earlier runs paid for them (saved rows) or may have paid (a reservation left by a crash) counts first, and an
attempt with no usage is counted at its worst case. A saved row is reused on a rerun for free. A call the API refused
(not billed) is not saved, so a rerun screens that meeting. A failed call, or a yes on a topic id the code doesn't
know, gives `read`, never `skip`.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic; 50 have
content, 46 of them sides or votes): it flagged all 50 (recall 100%, including all 46 with sides or votes). It skipped 3
of 60 (5%), all of them meetings with no Tier 1 content (3 of the 10 such meetings). The prompt leans toward `read`, so
the skip rate is low by design. Cost was $0.149 for the 60 ($0.0025 a meeting). Five of the 60 have no stored captions
and are `read` without a call.

### Name filter counts, local warehouse (#3162)

| `quote_name_filter` | before | after |
|---|---|---|
| kept | 101 | 100 |
| held_back | 13 | 43 |
| official | 199 | 170 |
| cut | 0 | 0 |

The 29 official quotes now held back carry a capitalised street, place or organisation name off the allowlist, or a name
that is neither on the roster nor heard as an official speaker. One resident quote moved from kept to held back.

### Date, time and tag exceptions, local warehouse (#3187)

Held-back turns in `meeting_reading_turn`, 2026-12-11, the same 149,367 rows filtered by the old and the new macro:

| `speaker_role` | turns | held back before | held back after |
|---|---:|---:|---:|
| official | 110,280 | 25,665 (23.3%) | 24,950 (22.6%) |
| staff | 18,055 | 5,440 (30.1%) | 5,309 (29.4%) |
| public | 20,047 | 5,480 (27.3%) | 5,431 (27.1%) |
| unknown | 985 | 314 (31.9%) | 303 (30.8%) |
| all | 149,367 | 36,899 | 35,993 |

906 turns now serve text and none moved the other way. `meeting_reading_side` did not change (41 `held_back`, 100 `kept`,
172 `official` under both macros). Most turns still held back carry a capitalised word off the allowlist (a person's or
an organisation's name, or an ordinary word starting a clause); the exceptions only take out dates, times and caption tags.

## Side reasons (#3566)

Why each public speaker was for or against, tagged from their stored turns against a fixed reason list per question, is in
`meeting_reading_side_reason` and `topic_place_reason`. See [Side reasons](side-reasons.md).

## `topic_place_meeting` vs `topic_meeting_year` (#3178, 2026-12-15)

`topic_place_meeting` (the per-government base for `topic_place_reading.meetings_discussed` and state county maps)
now builds as a full table from the exact same meeting universe as `topic_meeting_year`:
`data_center_meeting_mention` (minus `data_center_meeting_lean.excluded_no_item`) for `data-centers`,
`int_transcript_keyword_topic` joined to dated `event_documents` (`<= current_date`) for every other topic,
deduplicated by `meeting_source_map.meeting_key` (#3218), and excluding `student_event_video` (#2030).

Any remaining difference between `sum(topic_place_meeting.meetings)` and `sum(topic_meeting_year.meetings)` for a state
is strictly unplaced meetings whose recording has no mappable `jurisdiction_id` in `jurisdictions` (with a county
`geoid` or coordinates). The dbt test `assert_topic_place_meeting_within_topic_meeting_year` enforces that placed
meetings never exceed `topic_meeting_year` for any Tier 1 topic and state.
