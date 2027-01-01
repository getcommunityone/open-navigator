---
title: Meeting mentions
description: What each meeting turn mentions (places, roads, parks, businesses, projects, officials, people), found by code with no model call, and how it is served (#3264).
sidebar_label: Meeting mentions
---

# Meeting mentions (#3264)

Pass 1 gives verbatim turns. This step reads the stored transcripts again, in code, and lists what each turn mentions.
It is free (no Gemini or Claude call) and it does not change the Pass 1 prompt (owner, 2026-12-11: spelling is
post-processing, not a `{glossary}` slot).

It feeds the place page (#3354: for example River Run Park in Northport, hotel brands, the developer) and topic linking
(#3256: a data center meeting worded as "Project X" or "the Bell Road rezoning").

## How to run

```bash
python -m llm.mentions.extract --video-id u2u5LVKGJPk      # writes data/cache/gemini_audio/<id>/mentions.json
python -m llm.mentions.extract --dir data/cache/gemini_audio
python -m llm.mentions.load --dir data/cache/gemini_audio  # bronze.bronze_meeting_mention
dbt run --select stg_meeting_mention meeting_reading_mention
```

`turn_id` is the T1, T2 ... number Pass 2 gives each turn (`llm.claude.meeting_pass2.number_turns`), so it joins
`bronze_meeting_pass2_turn` and `meeting_reading_turn`. Each mention keeps its turn id and the turn's start second.

## Three layers, in this order

1. **Rules** (`llm.mentions.patterns`): roads and addresses ("Bell Road", "101 Seraton Drive", "I-65"), named features
   ("River Run Park", lakes, plazas, airports), organizations with a company suffix (LLC, Inc, Holdings ...), hotel and
   retail brands (Hampton Inn, Walmart), and "Project X".
2. **Gazetteer** (`llm.mentions.gazetteer`): the governments of the meeting's state (`public.jurisdictions`), the
   government's current roster (`public.person_government`), and project and company names
   (`topic_project_term` when #3256's seed exists, else `public.data_center_project` and its companies). Spelling is
   fuzzy (difflib ratio at least 0.88). `mention_text` stays as Gemini wrote it; the corrected form is `matched_text`,
   with `matched_id` (jurisdiction, project, company or roster person id). A one-word small-town name is matched only
   exactly and only for towns of about 10,000 people or more, because it is too often an ordinary word or a surname.
3. **spaCy NER** (`en_core_web_sm`) for other places, organizations and people. spaCy is an optional extra
   (`pip install "communityone-llm[mentions]"`), imported lazily. When spaCy or the model is missing, the step logs a
   warning and writes the first two layers only; the unit tests run without it.

Matching rules that keep the corrected form honest:

- Digits and roman numerals must agree: "Colossus X" is never matched to "Colossus 1", "Polaris Forge 2" never to
  "Polaris Forge 1". A project or company also needs every word to match closely (ratio 0.92, same word count).
- A state is matched only exactly ("Kentuck Park" is not Kentucky); "Kentucky Fried Chicken" is one organization.
- A surname alone ("Mayor Woodfin") matches only an official on the roster of that meeting's own government.
- The transcript read is the one the newest passed Pass 2 report used, so `turn_id` matches the bronze turns.

`match_method` is `gazetteer`, `pattern` or `ner`. (The issue's contract listed gazetteer and ner; `pattern` was added for
the rule matches, which are not a name list. Dated 2026-12-12.)

## Tables

- **Bronze** `bronze.bronze_meeting_mention`: PK (video_id, transcript_id, turn_id, mention_kind, mention_norm). Keeps every
  mention, private people's names whole (privacy is applied where data is served).
- **Mart** `meeting_reading_mention`: one row per (video_id, turn_id, mention_kind, served text); PK
  `meeting_reading_mention_id`; FK (video_id, turn_id) to `meeting_reading_turn`; FK `jurisdiction_id` to `jurisdictions`;
  `state_code`, `state`. Columns: `start_seconds`, `mention_text`, `mention_kind` (place, road_address, organization,
  project, official, person), `matched_id`, `matched_text` (added to the contract), `match_method`.

## Privacy (AGENTS.md)

- Only mentions in a turn that `meeting_reading_turn` serves reach the mart (flagged, student and flagged-private-speaker
  turns have no row, so their mentions are not served).
- `official`: served only when the roster of the meeting's own government matched it; the roster's name is shown.
- `person` not matched to an official: shortened to "First L." (titles cut) or dropped; dropped altogether in a turn whose
  text the name filter held back. `matched_id` is never set for a person. Nobody is enriched.
- `road_address` spoken by a public or unknown speaker loses the house number (a resident's own address).
- Test: `dbt_project/tests/assert_meeting_reading_mention_no_private_full_name.sql` returns any served person that is not
  "First L.". Python tests: `packages/llm/src/llm/mentions/tests/test_mentions.py`.

## Parks, venues and events (#3362, in progress)

The place page will get a "Parks and events" section (#3362). Its first piece is the finder,
`packages/llm/src/llm/mentions/subjects.py`, pure code with no model:

- `subject_spans(text)` returns each name with a `subject_kind`: `park` (a named park, plaza, square, greenway, beach
  or preserve, but not an industrial, business or trailer park), `venue` (an amphitheater, arena, stadium, coliseum,
  civic, convention or event center, pavilion or fairgrounds) or `event` (a festival or fest, a parade, a fair, a named
  cup, or a concert series called "Live at the ..." or "Holidays on the ..."). On an overlap the series wins over the
  plaza inside it, then the event, the venue and the park.
- `subject_key(name)` groups spellings that differ only in case, a leading "the", British spellings ("Amphitheatre")
  or punctuation. Names that differ in words ("Benz Amphitheater") are merged by the tracked-subject list (#3256).
- Tests: `packages/llm/src/llm/mentions/tests/test_subjects.py`, with the issue's first checks (Red Rocks
  Amphitheatre; Live at the Plaza, Government Plaza, the Mercedes-Benz Amphitheater and Snow Hinton Park; Kentuck Park
  and River Run Park).

Not built yet: storing these in `bronze_meeting_mention`, the `place_subject` mart, the
`GET /api/places/{jurisdiction_id}/subjects` route, the place page section and the widened Events topic.

## Speaker capacity (#3390)

What a public speaker says they are, from their own words, by code with no model call:
`python -m llm.mentions.capacity --video-id <id>` (or `--dir`) writes `capacity.json` next to `mentions.json`
(`packages/llm/src/llm/mentions/capacity.py`, version `capacity-v2` since #6027).

- **Only self-statements in public turns.** A turn counts only when its Pass 1 role is `public` and the speaker says it
  in the first person ("I'm a homeowner", "I own a restaurant", "on behalf of the … Alliance"). Nothing is guessed from
  tone, topic or opinions, and what someone else says about a speaker doesn't count.
- **Capacities:** `resident`, `neighbor` (lives next to, across from or near the site), `business_owner`,
  `advocacy_group` (with the group's name), `applicant`, `developer`, `parent`, `veteran` (owner, 2026-12-12) and
  `other`. `nonprofit` is set later, by the loader, when the named group matches an IRS-registered nonprofit in
  `mdm_organization`.
- **One row per speaker and capacity**, at the first turn that states it (`evidence_turn_id`), so a veteran who owns a
  business has two rows.
- **Privacy:** no verbatim words are written, only the turn id and the rule that matched. Clergy, patient, disability
  and immigration statements become `other` with no detail, and `other` is dropped when the speaker named any other
  capacity ("disabled veteran" gives `veteran` only). `parent` keeps nothing about the child or the school.
- **Decision (cloud worker 8, 2026-12-15):** a named group the speaker speaks for is `advocacy_group` in the library;
  the nonprofit upgrade needs the warehouse, so it belongs to the loader. Statements the chair makes when calling a
  speaker are not used yet.
- **Bronze (2026-12-16):** `python -m llm.mentions.capacity_load` (`--dir`, `--dry-run`) upserts every
  `capacity.json` into `bronze.bronze_meeting_speaker_capacity`: one row per `video_id`, `transcript_id`,
  `speaker_label`, `speaker_capacity` and `org_key` (the lower-cased group name, `''` when none; PK all five), with
  `speaker_org_name`, `evidence_turn_id`, `start_seconds`, `rule`, `version` and `extracted_at`. No text column. A row
  with a capacity outside `CAPACITIES` or no speaker is skipped. The mart picks the latest transcript per meeting.
- **Mart (2026-12-16):** `public.meeting_speaker_capacity` (`stg_meeting_speaker_capacity` over the bronze table). One
  row per `video_id`, `speaker_label`, `speaker_capacity`; PK `meeting_speaker_capacity_id` = md5 of the three. It reads
  the transcript of the meeting's latest passed Pass 2 read (the one `meeting_reading_turn` serves), and keeps a row only
  when its `evidence_turn_id` is a turn that model serves (FK `(video_id, evidence_turn_id)`), so flagged and student turns
  give nothing. Columns: `speaker_org_name` (for `business_owner`, `nonprofit`, `advocacy_group`, `applicant` and
  `developer`, else null; #6027 extends capture to named local businesses and company representative roles while keeping
  private resident home-owner/neighbor statements org-free), `master_org_id` (nullable FK to `mdm_organization`),
  `rule`, `jurisdiction_id`, `state_code`, `state`.
- **Organization match (#6027):** a named `advocacy_group` becomes `nonprofit` when its name, run through
  `normalize_org_name` (lower case, no punctuation, no "the" or Inc/LLC), equals the `org_name_norm` of exactly one
  `mdm_organization` row with `org_type = 'nonprofit'` and an EIN. Otherwise, any stated business, local business, or
  organization matches `mdm_organization` deterministically (unique same-state match, else unique national match; never
  guessed when ambiguous). The stated `speaker_org_name` is preserved even when `master_org_id` is null.
- **No sensitive value is served:** `accepted_values` tests on `speaker_capacity` (staging and mart) allow only the ten
  capacities above.
- Still to build: the `speaker_capacity` / `speaker_org_name` columns on `meeting_reading_side`.
- Tests: `packages/llm/src/llm/mentions/tests/test_capacity.py`, `test_capacity_load.py`.

## Setup

`spacy>=3.8,<3.9` and the `en-core-web-sm` wheel are the optional extra `mentions` of `packages/llm`
(`pyproject.toml`): `uv sync --extra mentions`. CI installs `requirements.txt` and `pip install --no-deps -e packages/llm`,
so it never needs the extra.

## Places, organizations and public figures for every transcript (#5463)

One Claude Haiku question per meeting (`llm.mentions.referenced`, prompt `meeting_references_v4`) reads every
transcript in `gold.event_documents`: YouTube, LocalView, meeting platforms and Open Publica. It asks for organizations,
outside leaders and places. A meeting already answered with v4 is never bought again.

- **What is sent:** the lines that may name someone or somewhere. An all-lowercase transcript is sent whole, because the
  capital-letter rules can't read it (on a 4% sample, 2026-12-28: 28.5% of LocalView, 2.6% of YouTube captions).
- **What is kept:** only items whose words are really in the transcript.
- **Names:** full names for officials, public figures and leaders of organizations (owner, 2026-12-28). Nobody else is
  stored as a person. Serving redacts other names in quotes to "First L.".
- **LocalView** transcripts have no timing, so their rows have no `start_seconds`.

### Private homes

Only the census tract is kept. `collect` looks the address up (Census geocoder, then point-in-polygon) in memory and
drops it before the answer is saved. There is no name, address or point for a home in any table or log, the home
address is never sent to Nominatim or written to `place_geocode_cache`, and lines that say it give no quote and no start
second. A home row never has a quote or a start second at all (a resident usually gives their full name with their
address, and the clip would play it), so a home adds its decision to the tract and never a clip. Anything with a house number that isn't plainly a business or public place counts as a home.

Not covered: the source transcripts themselves (bronze and `event_documents`) still hold whatever was said.

### Tracts

`python -m ingestion.geocode.backfill_places --places mentions` geocodes businesses, public buildings and other spots:
street addresses through Census, the rest through Nominatim (at most 500 a night, one a second). A Nominatim hit with no
street is a town or region and is dropped. Places are looked up newest first, so a capped night takes the latest
meetings. When the VPN cuts the connection to Census, the request is retried once from the home line. `meeting_place_tract` takes the tract of the block group holding the point,
in the meeting's own state. No match means no tract; a city center is never used.

### Served

`public.meeting_place_tract`, `public.meeting_entity_mention`, and `GET /api/places/tract/{tract_geoid}` (11 digits; a
saved neighborhood's first 11). Both tables stay off Neon until the owner decides, because they hold Open Publica rows.

### Nightly

`python -m llm.mentions.referenced.nightly`: submit meetings whose transcript arrived since 2026-12-29, collect finished
batches, load, geocode, build the two models by name. At most $1 a night, held twice: the job's own estimate and
`LLM_BUDGET_USD_MEETING_REFERENCES=1`. Counts and cost: the batch jobs page, "Meeting places". **The back catalogue is
not read by this job; that run needs the owner's approval.**

Install (once the owner says so), and stop:

```bash
cp packages/llm/systemd/meeting-places.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now meeting-places.timer
systemctl --user disable --now meeting-places.timer
```

Pilot: `python -m llm.mentions.referenced.pilot --out <file>` picks 500 meetings (200 Alabama).

### Pilot result (2026-12-28)

500 meetings picked (200 Alabama, 300 other states), 491 with something to ask.

| Measure | Result |
| --- | --- |
| Cost (actual tokens, batch price) | 0.39 US dollars, about 0.0008 a meeting |
| Meetings with a place | 421 of 500 (84%) |
| Places with a tract | 833 of 5,305 (16%) |
| Private homes with a tract | 482 of 954 (51%) |
| Spots (business, park, school and the like) with a tract | 351 of 2,112 (17%) |
| 50 random results against the transcript text | 38 right, 2 doubtful, 10 wrong |

Roads, neighborhoods and "other" get no tract by design. In all 50 the words were in the transcript; the wrong ones are
a wrong type or a misheard name (a generic "the sheriff", a law or a comparison city listed as an organization, a
surname plus department read as an office). Audio was not played. 24 of 1,093 answers were not readable and are not
re-bought.

Before the back catalogue: name lookups run about 4 a meeting at one a second, so all 372,000 transcripts would take
about 18 days of constant requests to the public Nominatim service (2026 meetings only, 78,000: about 4 days). Use
Census addresses only, or another geocoder, for that run.

## Home addresses from earlier extractions (#5560)

Owner, 2026-12-29: nothing is removed, blanked or trimmed in `bronze` or `gold`. A private home's address is hidden where
the site reads it, and its Census area is shown instead.

**What a reader sees**

| Where | A private home shows |
| --- | --- |
| Headlines, sentences, alerts and emails, when 10 or more homes are in its block | "an address in the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)" |
| The same, for any other home | "an address in northeast Springfield near Main St and I-20 (ZIP 35404)" |
| The same, when the record itself calls it a home, house or residence | "a home in …" |
| The same, when there isn't one known area | "a home (address not shown)" or "an address (not shown)" |
| Quotes and transcripts | "(address removed)", because a quote keeps the speaker's own words |
| Pins | a point inside that block or tract, marked as approximate |

- The area and a private person's name never stand together, because the two would say where that person lives. Wherever an
  answer gives the area (in words, as a place's label or as a pin), "Pat E." becomes "a person" in every text of that
  decision, and "[name]" in a quote. When a name can't be taken out cleanly, the area is left out instead. Officials keep
  their names.
- The area is also left out when the text gives several addresses.
- **Block or tract** (owner's rule, 2026-12-29, [#5636](https://github.com/getcommunityone/open-navigator/issues/5636)): a home is
  shown by its block, named by the streets around it, when the block has 10 or more homes and we can name those streets.
  Any other home is shown by its tract, an area of about 4,000 people, named by its part of town and up to two main roads.
  A home's block group, and the code of its block, are never shown. The tract's code is served as `tract_geoid`.
- A decision about homes in two blocks of one tract is said by the tract.
- All the homes shown by one area share one pin. The decisions map draws them as one dot that lists every decision.
- Near home lists a home's decision when that point is within the mile. It says "Approximate location" and
  gives no distance.

**How it works**

- **Which places are homes** (`stg_places__home_address`): a numbered street address is hidden as a home unless the address or
  a decision about it names a business or public place and nothing says home. Rules can't tell for most addresses, so most
  are hidden, and the site calls them "an address" unless the record says home (`is_called_home`).
  - One address in one city has one answer, from every meeting that names it.
  - Text that starts with a number but may be no address ("12 Example" as a facility) has no answer (`is_home` is empty), and
    the public views leave it out.
  - A house number is needed: "10th Avenue", "Highway 31", "200 North" and "100 block of" have none.
  - A road or junction (corridor, intersection, street, bridge) counts only when its text also holds a numbered address.
  - A facility with a name of its own, and a public body's building, is a public place.
  - Words in a street name ("Center Street") and the place's own city name ("Asbury Park") don't count. Neither does a street
    said without its "Street" ("12 Example Park"), unless the reading gives the place a type of its own, such as a park.
  - A short-term rental is a home.
- **`gold.event_place_home`** (one row per place, private) says whether a place is a home, and gives its area and the
  point inside that area. **`gold.event_decision_home`** (one row per decision) says what a decision that names a home is
  served with.
- **The public views** (`dbt_project/macros/served_home_area.sql`) join those two. A place with a number in it that has no
  answer yet isn't served at all, so an address nobody has checked is never shown.
- **A decision's other ids** (its subject, laws and money items) are left out when they spell a home's address, in any of the
  ways the reading writes one.
- **The id of a home** is random, made once and kept in `bronze.place_home_id`. Nobody can find it by trying known
  addresses.
- **The area:** `python -m ingestion.geocode.home_tracts` asks the Census geocoder and keeps the tract, block group and 2020
  block (`bronze.place_home_tract`). A block counts only inside that tract. Without an answer, the tract that holds the point we had is used. A match outside the
  place's own recorded state is a wrong match, and that home has no area and no pin. The pin is the
  Census Bureau's own point inside the block, or a point on the surface of the tract's block groups joined together, so it is
  always inside the area.
- **The names** come from public Census files. `python -m ingestion.census.block_streets` reads the 2020 TIGER/Line edges and
  faces of each county with a home (about 20 MB and a few seconds a county, not kept) and the 2020 count of housing units, and
  stores three small tables: `bronze_census_block_outline_2020`, `bronze_census_block_street_2020` and
  `bronze_census_tract_road_2020`. A county is read once. The dbt model `int_census__home_area` writes the names:
  - A street bounds a block when it has the block on one side and another block on the other. At least two named streets must
    make up at least half of the outline, and up to four are named. A street on less than 5% of it is left out. Creeks, rail
    lines and unnamed roads are never named.
  - A tract's town is the city or community where at least half of its people live, else such a township, else the county. Its
    part of town is "central" within about a third of the town's radius, else a compass direction. A tract that holds nearly
    the whole town is "the Springfield area". Main roads are the Census Bureau's primary and secondary roads.
  - Connecticut's homes keep the tract's number ("Census tract 125.02"), because its county codes changed after 2020. So does
    a tract whose files aren't loaded yet.
- **The words** come last. The API takes the address out as before, and `core_lib.privacy.home_area` then writes the
  sentence (`api/home_words.py`; the search-engine pages, weekly email and topic alerts call it too). It never sees the
  address.
- **The area's name** is written in one place, `int_census__home_area`, to stand after "in". `web_app/src/utils/hiddenAddress.ts`
  recognizes it, to hold back quotes and lead stories about a home, so change both together.
- The nightly meeting-places job builds the home tables after its lookup. Each build points the public views at the new table
  before the old one goes (`republish_home_views`), so decision pages keep working during the run.
- A database whose public views are older than this change has no way to say which address is a home. Until its views are
  published again, the API leaves out every place with a number in its text (`api/home_places.py`).

**To undo:** revert the change and publish the public views again. No stored row was changed, so there is nothing to put
back.

**Not covered**

- `public.event_decision` still holds the text as it was read. The API hides addresses when it answers, so a program that
  reads the database directly sees them.
- The API's address filter misses some, as it did before this change. On 2026-12-30 we asked for all 2,313 decisions that give
  a home's house number: about 100 sentences and 32 headlines still held a home's address. Most say the place is a business,
  or give the street without a word like "Street".
- The home rule is a guess from words. In a sample of 40 exact pins, 38 were businesses or public places and 2 were
  short-term rentals, which now count as homes. In a sample of 40 numbered places with no pin, about 8 looked like homes;
  most were streets said without their "Street", which now count as homes too.
- When one meeting gives an address under two ids, once as a public place ("the old school"), that reading is shown with its
  address: 9 places.
- On 2026-12-30 the rule hid 12,711 readings of an address and showed 879 as public places. The record says home for 317 of
  the hidden ones.
- `public.event_bill` and `public.event_financial_item` keep ids and texts that can hold a home's address. No page or API
  answer gives those ids.
- Homes from the #5463 read keep a tract and a block group in `bronze`. `meeting_place_tract` serves only the tract. Homes read
  before 2026-12-29 have only the tract, because their address was dropped.
