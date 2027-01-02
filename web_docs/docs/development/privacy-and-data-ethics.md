---
title: Privacy and data ethics
description: The privacy rules every agent and contributor follows (public roles vs private people, sensitive data, minors, scraping, AI tagging, contact, users' data) and the laws behind them.
---

# Privacy and data ethics

Issue: [#1080](https://github.com/getcommunityone/open-navigator/issues/1080). Decided 2026-11-26 at the owner's
request: be legally compliant at a minimum, be ethical by default, and treat citizens' privacy as a top priority. The
binding rules are in `AGENTS.md` under "Privacy and data ethics", and the review scan is in `.claude/review-rubric.md`.
This page gives the reasons.

## What we hold, and about whom

| Who | Examples | What we may hold and show |
|---|---|---|
| Public roles | elected officials, appointed board members, staff acting in their role | Name, office, official email and phone, official photo and biography, votes, statements at meetings, terms of office. Each item comes with its source. Email and phone are served for current officials only, and never a personal mailbox such as a Gmail or Yahoo address (#2363) |
| Organizations | companies, nonprofits, churches and schools as institutions, developers | Names, public filings (990s, registrations), mentions in meetings and decisions, grants |
| Private residents | people who spoke at public comment, applicants named in a case | Only what the record says. Names are shortened to "First L." in served data. Nothing is added from elsewhere |
| Our users | people who sign in | Their sign-in identity and what they choose to save. See "Our users' data" below |

**Public pay** (owner, 2026-12-08, [#1398](https://github.com/getcommunityone/open-navigator/issues/1398)): the pay of
elected officials and department heads may be held and shown, with name, title and department, only as a government's
own official payroll portal publishes it, with the source link and the date fetched. Rank-and-file employees' pay is
shown only as aggregates (Census ASPEP), never per person. Third-party aggregators are not used. See
[Census ASPEP public payroll decision](aspep-public-payroll-decision.md).

**Officials' own published biographies** (owner, 2026-12-17,
[#4403](https://github.com/getcommunityone/open-navigator/issues/4403)): a biography an official published about
themselves on their government's own site is shown as published, family mentions included, because it is their own
public statement. One that mentions family is flagged (`biography_names_family` in `GET /api/jurisdictions/{id}/bodies`)
so it can be reviewed, and is never hidden for that alone. The relatives it names are never linked, tagged, searched or
added to from any other source.

A public meeting is a public record, but that doesn't make a resident a public figure. Someone who spoke for three
minutes about a rezoning is shown with the quote and where it was said, and nothing more.

**Bronze keeps the source whole; privacy applies where data is served** (owner, 2026-12-07,
[#2313](https://github.com/getcommunityone/open-navigator/issues/2313)). Bronze holds everything a source gives us,
names included: Open Publica's `speaker_names`, for example, are kept in `bronze_openpublica_transcript`
([#2296](https://github.com/getcommunityone/open-navigator/pull/2296)), and the full name of each public speaker in
their summaries is kept in the private map `bronze.bronze_openpublica_comment_speaker`
([#2785](https://github.com/getcommunityone/open-navigator/issues/2785)). The served table,
`gold.openpublica_meeting_comment`, shows private people only as "First L.". The rules on this page govern what leaves
bronze for gold/public serving models, the API and the site. Enriching a private person from other sources, tying
sensitive traits to them, and naming minors stay off limits in every layer.

**No person-to-address MDM bridge** (2026-12-18,
[#4190](https://github.com/getcommunityone/open-navigator/issues/4190)): gold must not link a private parcel owner's
name to a home address. The `mdm_bridge_person_address` mart was removed for that reason. Details:
[No person-to-address MDM bridge](mdm-person-address-bridge-decision.md).

## Names and addresses in quoted meeting text

Issue: [#1468](https://github.com/getcommunityone/open-navigator/issues/1468). The site quotes meetings word for word:
transcript excerpts, public-comment quotes, search snippets, decision statements and agenda passages. A verbatim
quote can carry a resident's full name even when the speaker label beside it says "First L.": the chair calls "Next,
John Smith of 412 Elm Street", a speaker says "my name is Mary Ann Smith", or someone names a neighbour.

**The rule.** Before any meeting text leaves the API, one shared step rewrites it. Where the table says "(address removed)",
a decision's own headline and sentence say it in words, naming the area when we know it: its Census block by the streets
around it when 10 or more homes are in it, else its part of town, "a home in northeast Springfield near Main St and I-20
(ZIP 35404)" (#5560, #5636, [how it works](./meeting-mentions.md#home-addresses-from-earlier-extractions-5560)). Quotes keep the bracket.

| In the text | Served as |
|---|---|
| A private person's name ("John Smith", "Mary Ann Smith", "my neighbor Bob Jones") | "First L." ("John S.", "Mary S.", "Bob J.") |
| A surname after a courtesy title ("Mr. Smith") | Its initial ("Mr. S."). "Dr. King" is kept: proclamations mean Martin Luther King (#5570) |
| A street address after "I live at", "my address is", or "of / at / from &lt;number&gt; &lt;street&gt;" | "(address removed)". The mask ends at the street suffix, so the words and punctuation after the address stay in the quote (#4621). Older stored text that says `[address]` is shown the same way |
| A street address with no such words before it, a numbered street included ("4127 88th Street demolition ordered") | "(address removed)" (#2607, #5543) |
| A full date before a name that ends in a street word ("5-26-26 Example County Fiscal Court Meeting"); a house number after the date is still an address | kept (#5551) |
| An address said without its street word, in a sentence about a home ("Short-term rental at 41 Example Hollow"): with capitals, after "at" or "for" or at the start, and never a count, time or route ("tabled for 60 Days", "Highway 69 North") | "(address removed)" (#5543) |
| An address taken out of one field of a record (a decision's sentence) and still in another (its headline), also when it is said shorter there | "(address removed)" in both, unless that field is about a business (`hide_same_addresses`, #5543). An answer that shows a headline without its sentence still reads the sentence for this check and never serves it (`WithDecisionSentence`) |
| An address one decision of a meeting hides, and still in that meeting's summary, headline, spending or another decision on the meeting's page | "(address removed)" in all of them, by the same rule (`redact_response(one_record=True)`, #5559) |
| An address in a sentence about a business or public place (a store, restaurant, company, data center, school, city hall), with nothing about a home | Kept (#4420) |
| A meeting place in a notice ("The meeting will be held at 2201 University Blvd.", "City Hall Council Chambers, 2201 University Blvd."), with nothing about a home | Kept (release review v1.0.0-rc.1) |
| An address after a speaker's name (of / from / at / on, or none: "Mike Smith of 45 Elm Street", "Jane Doe at 12 Oak Avenue", "Mike Smith 45 Elm Street"), even when a public place is named in the same sentence | "(address removed)" (release review v1.0.0-rc.1) |
| The same with no street word, after a person's name and of / from / at ("Jane Doe of 12 Example Hollow"), then every other number on that named street in the same text | "(address removed)" (#5684). A company, a group, a count or a time keeps its number ("Jane Doe of 12 Example LLC", "from 9 AM") |
| Two capitalised words right before "of" or "from" and a removed address, when the second is no everyday word | Shortened to "First L.", even when we don't know the first name (#5684) |
| Any private name in a school board's meeting (a resident there may be a student) | `[name]`, a lone first name included |
| A roster official of that government (`person_government`, `body_membership`), or a state-level official of that state | Kept as said |
| A name right after an office title ("Councilman Joe Roe", "Superintendent Dana Whitley") | Kept: a public role |
| A widely known public figure on the reviewed allow-list (`trending_term_public_figure` seed) | Kept |

**How a name is found.** No model, no network and no lookup about anyone. A name is the words after a cue ("my name
is", "next speaker is", "I'm", "this is", "thank you", "Mr./Ms./Dr.", "my neighbor"), or a known given name followed
by capitalised words that aren't ordinary words, places or roles. The given names are the aggregate list speaker
introductions already use (#1231, #1245): first names carried by at least 4 people in the person master or shared by
at least 2 officials, with no surname or person attached. The step is conservative: when a pair might be a name, it is
shortened. A name followed by an organisation or place word ("John Smith Park", "Jones Construction") is an entity's
name and is kept. `<mark>` highlighting from `ts_headline` survives the rewrite.

A headline in Title Case capitalises what happened as well ("John Smith Settlement Authorized"). A result word right after a
name (`RESULT_WORDS`: settlement, lawsuit, variance, approved, denied and so on) doesn't make it an entity's name, so the
name is shortened. A fourth word is part of the name when the ones before it are given names and the capitals end there
("Maria Ann Rose Smith"). Neither rule applies when "the" or another capitalised word runs into the name, except a verb or
what the person is ("Honoring", "Applicant"). A middle initial is part of the name ("John A. Smith"). An ordinary headline
word is never a surname (`_THING_WORDS`: contract, budget, area and so on), so "Austin Lease Agreement" names no one. When a
word is missing from these lists, add it there with a test (#5548).

Some names end like ordinary words ("Kelly", "Jared", "Fleming", "Reilly"), and some are ordinary words ("Mark", "Bill",
"Joy", "April"). A stored list tells them apart: the words our own headlines and meeting summaries also write in lower case
(`_ordinary_words_data.py`, rebuilt with `python -m core_lib.privacy.ordinary_words --write`). "Kelly" and "Fleming" aren't on
it, so they are names; "planning" is, so "Austin Planning" is not. After a first name that is also a word, the next word must be
neither an ordinary word nor part of an organization's name ("Mark Smith" is shortened, "Grant Agreement" and "Art Deco" stay).

A surname that ends a place's name is still a surname: "John Hills" and "Mary Falls" are shortened. Only whole pairs on a list of
real towns stay ("Holly Springs", "Beverly Hills"; `_NOT_A_PERSON`), and not even those where the text says it is a person: after
"my name is", "Ms.", "Applicant" or a zoning case number, before "(resident)", or in a school board's text. A neighborhood that isn't on the list is shortened too: we would rather blur a place than show a person.

An applicant named right after a zoning board's case number ("ZBA 12-26, Jane Smith: variance") is shortened whatever the
first name is, and to an initial when only the surname is given. A company whose name says so ("Smith Homes LLC") stays (#5570).

**Which word is the first name (#5610, 29 December 2026).** A decision's record names its speakers by an id written from their
name, usually first name first but not always. "First L." made from the first word of "whitfield_karen" would show the whole last
name. `core_lib.privacy.name_order` tells the order from the two words: a stored list says how much more often each word is a first
name than a last name (single words carried by at least 4 people, no person in it; rebuilt with
`python -m core_lib.privacy.name_order --write`). A name is turned round only when its second word is known as a first name. When
the words don't settle it, no name is shown. We checked it on names the list had not seen: 9,622 two-word names of current
officials, one in five, with the list rebuilt from the other four. Written first name first, 94.0% stayed as they are, 5.7% were
left out and 0.2% were turned round by mistake. Written last name first, 79.7% were turned round, 18.4% were left out and 1.9%
would still show the last name.

**The people inside a decision's record (#5610).** `api/decision_voices.py` reads a decision last, after the site's name filter:

- **Ids.** A resident's id keeps the first name and an initial, or only the role when the order can't be told. An official's id
  stays: the titles are one list, `_ROLE_PHRASES` and `LEAD_TITLES` in `api/routes/decision_people.py`, and
  `web_app/src/lib/speakers.ts` has the same ones. At a school board no resident's id is served, on the page, on the cards or in
  search. An id written from what the item is about ("lien_karen_whitfield") loses the name too.
- **Text.** It stays as the site's filter left it. If the full name of a resident the ids name is still there, first and last name
  next to each other in either order, it reads "[name]". A single word is never touched: it can be the town's name, a business's
  or somebody else's. The name also stays when it belongs to an official, a council or board member, staff, somebody the text
  says was appointed or elected, or an organization or place in the decision.
- **Cards.** Search results, maps and lists don't carry the ids the text rule needs. They show what the site's filter leaves.

**A sensitive detail never stands beside a name (#5610).** A resident's story in that record about health, disability, age, faith,
race or ethnicity, immigration, orientation, being a victim, a criminal record or money troubles (`core_lib.privacy.sensitive`)
loses its id, and the name in it reads "[name]", in its headline too. So does the same person's name in another text of the
decision that touches such a subject. What was said stays. A child loses the name and the id in the whole decision, whether the id
says "student" or the text gives an age under 18 or a school grade.

When the filter keeps a phrase that starts with such a word, it looks again at the words inside it, so "Grant Maria Doe Permit"
still loses the surname. An official on the roster as "Edward" or "William" is also kept as "Ed" or "Bill".

Two people named one after the other, as in captions and lists with one name a line, are read as two ("Maria Doe John Q. Smith
is next"). "Sen" is a title only when a name follows it ("Sen. Jane Doe"); otherwise it is a surname ("Maria Sen"). A name split
over two captions is removed from both.

Some surnames are common words or end a place's name (#5574). One function (`_word_surname`) decides for all of them, in this
order:

1. **A clear sign of a person: shortened, whatever the word is.** The name comes right after "my name is", "I'm", "Mr.", "Mrs.",
   "Ms.", "Applicant", "Resident" or "Petitioner", or right before "(resident of Ward 2)", ", a resident," or "Jr."
2. **A clear sign of a place, a day, a law or an institution: kept.** A word before it says so ("at Curtis Hall", "Residents of
   Maggie Lane", "the Town of Hope Mills", "Proclaiming India Day", "under Taylor Law"), a word after it does ("Lincoln Hall roof",
   "Franklin Street campus", "Martin Hall Basketball"), or it is one ("Supreme Court", "First Baptist Church", "Chase Bank"). It
   stays when it "said" or "asked" something too: "Grace Church requested a permit".
3. **A weaker sign of a person: shortened.** What a person does comes right after the name ("spoke", "asked", "requested"), or an
   address we remove, or "who". Or "moved by", "on behalf of" or "in memory of" comes before it, or a zoning board's case number, or
   the name has a middle initial or a common second first name ("Susan J. Lane", "Susan Ann Lane").
4. **No sign: what our own text shows.** We looked at what a first name before each word turned out to be in our headlines, agenda
   items and meeting summaries:
   - **Mostly people, shortened:** Banks, Bridges, Fields, Good, Hall, Little, Long, Mills, Powers, Rivers, Short, Waters and Weeks.
     "Motion by Susan Hall" becomes "Motion by Susan H."
   - **Mixed:** Day, Law, Laws and Parks. Shortened when nothing capitalized runs into the name and the first name is only a first
     name ("Comments from Susan Parks"). "Greater Augusta Day", "Rose Day" and "Houston Parks" stay.
   - **Mostly places, kept:** Bank, Bridge, Church, Court, Fair, Field, Justice, Lake, Lane, Mill, Park, Place, Plant, Point, Post,
     Power, River, Store, Street, Towers and Way. A resident listed with no sign at all ("Speakers: Ann Doe, Mary Lane") stays in
     full: here we can't tell her from a street.

A few pairs that are real towns, halls, laws or a company ("Perry Hall", "Hope Mills", "Taylor Law", "JD Powers";
`_PLACES_LIKE_PEOPLE`) are kept when there is no sign, and the names of a few people everyone knows ("Rosa Parks"; `_KNOWN_NAMES`) are always kept. A town whose name
reads as a person's is shortened when it does what a person does ("Moses Lake asked"), unless the words before it say it is a town.

In a school board's text such a name is masked with no sign either, for both groups, because it may be a student's. A sign of a
place still keeps it ("Repairs at Emily Park"), and so does a word from the second list after a full name ("Floyd Lamb Park").

A person listed in bold as a resident, a neighbor or a homeowner is shortened whatever the first name is: "**Zork Quenby**
(resident)", "**Zork Quenby (Ward 2 resident)**", "**Zork Q. Quenby**, a District 2 resident". An official listed by title
("**Councilmember Quenby** (resident)") stays.

Only a zoning board's case number ("ZBA 12-26") is a sign of a person. In our text the words after other case numbers are nearly
always a place or a subject, so "Case 24-10 Highland Park" stays, and "Case 12-26 Susan Quenby" is shortened as it would be anywhere.

An alley is an address when a street number and its name come before it ("41 19th Alley", "near 41 Example Alley"). An ordinance
vacating an alley keeps its words. The dbt macro below doesn't mask alleys; the API does, when it serves the text.

**Where it runs.**

- `core_lib.privacy` (`packages/core-lib/src/core_lib/privacy/names.py`) holds the redactor. `api/privacy_redaction.py`
  applies it to every endpoint that serves meeting text (`redact_response`), with the officials of each row's own
  place. The officials index is read from the served tables once an hour; if it can't be read, every name is shortened.
- Every served excerpt endpoint goes through it: `/api/search` (meeting, transcript, agenda/minutes, decision and topic
  results), `/api/trends/terms/{id}/evidence`, the topic routes (`/meetings`, `/states`, `/decisions`, `/outcomes`,
  `/upcoming`, `/companies`, `/organizations`), the data-center routes (`/meeting-mentions`, `/positions`,
  `/speakers`, `/comments`, `/agenda-items`, `/job-claims`, `/projects`, `/decisions`, `/vote-decisions`,
  `/hearings`), the policy-question routes, `/api/meetings`, `/api/meeting/{id}`, `/api/meeting/{video_id}/transcript`,
  the meeting comparison and document gaps, `/api/decision/*`, `/api/decisions`, `/api/lenses`, `/api/chat/meetings`,
  `/api/organizations/{id}` and `/api/short-term-rentals/companies`. `tests/test_privacy_redaction_api.py` fails when
  one of these returns without it, or when its response model has a text field the step doesn't cover.
- A transcript on the meeting page is filtered once, as one text, in a thread (`core_lib.privacy.served.redact_cues`). In a
  school's meeting a student's first name on its own reads "a student", and a line that ties a faith to a removed name is left
  out. That holds for our own transcripts (#5993) and for Open Publica's (#5911), whose place is read from both
  `event_documents` and Open Publica, so a school district known only by its type gets the school rules too.
- **Copies of a record's words** (#5551): the weekly edition (`/api/editions/{id}/{week}`), the weekly email and the topic
  alerts by email, text and bell (`core_lib.notify`), the money lens (`/api/money-flow`), local legislation on its page
  and in search, and past weekly editions in search. Text is filtered before it is cut to fit or its matched words are
  marked. The API and the emails share one module, `core_lib.privacy.served`, so a decision reads the same on its page and
  in an inbox. When the officials can't be read, an email shortens every name. A legislation number that is a street address
  is left out.
- **A school board is known by any of three things** (#5551): the place's name, its type (`school_district`) or the
  meeting's body. Each of those copies passes all three it has, so a name there is "[name]" wherever the title shows.
- **Titles of meetings still to come** are shown on the site as the agenda or notice has them (`/api/topic-upcoming`, a
  town's Coming up list): the addresses in them are where a meeting or a service is. The same title in an alert or an email
  is filtered, because those can't be taken back, so a meeting place may read "(address removed)" there.
- **The text search engines and link previews read.** The title, description, body text and list of recent meetings that
  `api/seo_detail.py` writes into a meeting, committee, decision or legislation page are built from the record after the same
  step (`private_row`, #5547), so a page never tells a search engine more than it tells a reader.
  A record's words are compared as one, so an address one decision hides goes from the meeting's summary too. A
  committee's name or a meeting's title that the filter would change is left out and the plain label stands in for it
  ("Governing body", "[Committee] meeting" and the date): a few of them are really a video's title, with a resident's
  name in it.
- The dbt macro `redact_person_names` (`dbt_project/macros/redact_person_names.sql`) is the SQL twin for stored
  excerpts; `trending_term_evidence` applies it before `ts_headline`. Since #4617 it uses the same address-masking
  patterns as `core_lib.privacy.NameRedactor` (personal cues, `of / at / from / on`, sign-up-sheet `Name, <address>`,
  bare house-number addresses with the measurement-word filter, caption-split house numbers, and the full 39-suffix
  street list), plus strong-cue names and courtesy titles. It stays mask-only: the API redactor keeps business and
  public-place addresses, roster officials and public figures, and handles weak/greeting cues, bare-name shortening,
  school-board `[name]`, and legacy `[address]` masks. Other marts store the raw passage in the private warehouse and
  rely on the API step.

**Limits.** A name with no cue and no known given name ("Tatum Okafor said") can pass, and so can a single surname.
A property address in a land-use decision is masked unless its sentence is about a business and says nothing about a
home: "special use permit for a convenience store at 1200 Maxham Road" keeps it; "rezoning of 12 Main Street from
residential to commercial", "the fence at 1 Pinehurst Drive" and any address after "I live at" or a speaker's name lose
it. When a sentence could be either, the address goes. The full recording stays linked: it is the government's record.

**An address in a field of its own follows its headline
([#5529](https://github.com/getcommunityone/open-navigator/issues/5529)).** `decision_place_label` holds a decision's
address apart from its words. `address_may_show` (`api/privacy_redaction.py`) decides whether it's served: not when the
filter would hide it in the headline's sentence, nor when the decision's own sentence hides it. A road or a crossing
without a house number stays. The policy question rows (`place_label`) and the Topic map of Reels both use it, and Reels
adds stricter rules of its own.

**Meeting notices and speakers (release review v1.0.0-rc.1, 2026-12-18).** After "of" or "from", an address is kept only
when the capitalised words just before it name a business or public place ("Acme Paving LLC of 300 Industrial Parkway"),
because "Name of/from address" is how a speaker is introduced. Before a comma, the same run of capitalised words decides
("City Hall Council Chambers, 2201 University Blvd." is kept; "At City Hall, Mike Smith, 96 Maple Street" is not). "Is/are/
will be held at" marks a public meeting place, and the home words still veto it ("held at my house at 45 Elm Street").
After "at", "on" or no word at all, capitalised words that name no place ("Jane Doe at 12 Oak Avenue", "Mike Smith 45 Elm
Street") mark a speaker, and the address goes even when the sentence names a public place. Meeting-place nouns (council
chambers, municipal building, community center, annex building and the like, never event phrases such as "public
hearing") count only in the name just before the address, not anywhere in the sentence. When that name or a notice shows
the address is a public place and it ends its sentence, the next sentence's words don't decide it; for any other address
they still can ("John Smith at 45 Elm Street. We live there." loses it). The dbt macro `redact_person_names` also masks
all of those speaker addresses (`of / at / from / on`, sign-up-sheet comma, and bare), and does not keep meeting-place
addresses (#4617).

**Surnames that are also place words (#4616).** A two-word capitalised name ending in a business word that is also a
surname (`church`, `plant`, `bank`, `store`, `shop`, `grill`, `cafe`, `bar`, `tavern`, `plaza`) counts as a speaker —
so the address is removed — when the first word is a known unambiguous given name (not a place-modifier word such as
`Power`, `Baptist`, `Grace`, `Bethany`, `Ford`, `Lake`, `Chapel`, `Temple`, `Realty` or `Utilities`, not a possessive
like `Joe's`, and not preceded by a place prefix such as `St.`, `Mt.`, `Ft.` or an article such as `the` or `a`).
"Mike Church of 45 Elm Street spoke.", "Robert Plant, 45 Elm Street, spoke." and "Mike Plant at 45 Elm Street spoke."
lose the address, as do "Mr. Church" / "Mrs. Plant" and "Mike A. Church" (middle initial). Longer place phrases and
real places ("the First Baptist Church at 45 Elm Street", "Main Street Grill, 45 Broad Street", "St. Mary Church, 100
Main Street", "Power Plant, 500 Industrial Blvd.") keep theirs.

**Business addresses (owner, 2026-12-17, #4420):** "we dont want personal adresses. In general business addresses i think
are ok." The rule is in `core_lib.privacy.names` (`_business_address`): a business or public-place word in the same
sentence, and no word about a home, a household or the speaker (I, my, we, live, residence, house, fence, yard,
short-term rental and the like). The dbt macro only masks; it leaves this exemption to the API because sentence-window
and lookbehind checks ("funeral home", "nursing home") cannot safely run inside an inline `regexp_replace` expression,
so a stored excerpt (`trending_term_evidence`) fails closed and a business or meeting-notice address stays
`(address removed)` when served.

## Sensitive data

Health, religion, race or ethnicity, immigration status, sexual orientation, disability, criminal history, personal
finances and precise home location are never tied to an identifiable private person.

- **Health.** We aren't a HIPAA covered entity or business associate, so HIPAA doesn't bind us. We treat health
  details as if it did. A resident who mentions their cancer in public comment isn't tagged with it, and no table
  links a person to a condition. Counts with no one identifiable, such as "12 speakers raised water quality", are fine.
- **Religion, schools, family.** A church or school may appear as an organization. We never record that a private
  person attends one.
- **Voice fingerprints (owner, 2026-12-14, [#3559](https://github.com/getcommunityone/open-navigator/issues/3559)).**
  A voiceprint is biometric data. We make voiceprints only of public officials, never of residents, public speakers,
  other staff or minors, and only in a state whose law is confirmed. Storing meeting audio is not a voiceprint. The
  laws and the per-state table: [Voice fingerprints and biometric law](voice-fingerprints-and-biometric-law.md).
- **Quotes on sensitive topics (#1135).** On Drugs and overdoses, Domestic violence, Homelessness and shelters,
  Immigration and sanctuary, and Homeless encampments, a topic tile's evidence quote is dropped when a speaker talks
  about their own status in the first person: "I am homeless", "I'm undocumented", "I'm in recovery", "my husband beat
  me". The tile then shows no quote. A quote about policy ("fund forty more beds at the homeless shelter") is kept.
  The rule is in dbt (`topic_transcript_link`, macros in `dbt_project/macros/sensitive_topic_evidence.sql`) and reads
  the quote and up to 400 characters either side of the first mention, because the highlight can cut the first words of
  a sentence. A dbt test (`assert_topic_transcript_link_no_first_person_status`) fails if a served quote still matches.
  **Limits:** it is a word rule, not a reader. It misses status said without the first person ("as a homeless man")
  and in words it doesn't list, so it narrows the risk rather than removing it. A resident can still ask to hide or
  remove a quote (see Correction and removal).

## Minors and students

We never name, quote or tag a child or student identified in a meeting or document. School board meetings often
discuss individual students; FERPA protects education records, and we don't republish what a meeting let slip. We
don't create accounts for users under 13 (COPPA).

Changed 5 Dec 2026 ([#2021](https://github.com/getcommunityone/open-navigator/issues/2021)): topic passages and
counts keep out student events, and school-district passages lose first names.

- **Student events.** A recording whose title marks a student event (banquet, graduation, commencement, awards,
  recognition ceremony, senior night, honor roll, honors night, scholarship night, signing day, student showcase or
  celebration, prom, pep rally) serves no passage and counts as no meeting in the topic endpoints (`/api/topics/...`,
  the story pages, topic outcomes, timeline and policy lists). A title that also names a board, council, commission,
  committee, meeting or session is a meeting with a recognition item, so it is not dropped here; the next rule covers
  it. The dbt mart `student_event_video` (one row per `video_id`) lists these recordings, and the API applies the same
  title pattern (`core_lib.privacy.student_passages`) to `event_title`, so a serving copy without the mart filters the
  same way.
- **First names in school-district passages.** In a passage from a school-district recording (the jurisdiction or
  title names a school board), a standalone given first name (from `news_given_names`, Title Case, a whole word, not in
  `news_given_name_ordinary_words`) becomes "a student". A name after a title ("Dr. Maria Lopez"), a word of the
  jurisdiction's own name and a first name of the government's own officials are left. "Jan", "April", "June" and
  "August" are left where the words beside them say it is the month ("June 9", "April vacation", "in June", #5547). When
  a religion word (church,
  mosque, synagogue, temple, faith) shares a sentence with a removed name, the whole passage is withheld, because a
  religion is never tied to a private person. `redact_text` in `api/privacy_redaction.py` runs it for every served
  text field.
- **School board recordings, one rule (#3011).** The dbt model `int_school_board_recording` (one row per `video_id`,
  primary key `video_id`) is the single list of recordings that are school board meetings. A recording is on it when
  the government is a school district or its name says school, ISD, USD or board of education (`matched_by` `name`);
  when its title says school board, school district, school committee, board of education, BOE, USD, ISD, or a district
  acronym such as "MPS Board Meeting" (`title`; "BOE" beside "commission", "CRA" or "equalization" is a county Board of
  Equalization and stays out); or when it is a bare "[Special] [Called] Board Meeting" on a channel with two or more
  recordings caught by name or title (`channel`), which finds a school board's channel filed under a city or county.
  `data_center_meeting_mention` (and so `data_center_meeting_lean`, `data_center_meeting_position`,
  `data_center_public_comment` and `data_center_project_mention`), `data_center_comment`,
  `data_center_openpublica_comment`, `meeting_speaker_intro` and `int_trending_term__meeting` hold those recordings
  out. The singular test `assert_school_board_recording_held_out_of_data_center` fails if one reaches a served data
  center table, and names `EWOsvyEvvg4` and `c1gCPwSRjVM`. Last, a recording the unit readings (#3006) held back as a
  school board from its captions (superintendent 10+ times, school words over 3x council words) is on the list as
  `reading` (#3323), read from `stg_meeting_reading__meeting`. On 2026-12-18 that added 3 recordings the other rules
  missed (two of Montgomery's, still in `meeting_comment` and `meeting_passage_speaker` until those protected marts
  are next built).
- **Precomputed marts and prod sync (#2030).** `topic_meeting_year`, `topic_place_meeting`, and
  `int_browse_entity_transcripts` (which feeds every browse count mart) anti-join `student_event_video` on their next
  rebuild (incremental/guarded for protected `topic_place_meeting`, never rebuilt from scratch). Outcome example lists
  (`api/routes/topic_outcomes.py`) and timeline milestones (`api/routes/topic_timeline.py`) also filter student-event
  titles inline before returning rows. **Prod sync decision:** `student_event_video` stays warehouse-only and is **not**
  added to `packages/hosting/src/hosting/neon/sync_public_to_neon.py`, because served API routes filter inline via
  `core_lib.privacy.student_passages.student_event_sql_predicate` (no runtime table dependency) and precomputed count
  marts exclude student events before syncing to Neon.

## Scraping

We collect public information the way a careful person would, only faster:

- **Public pages only.** We never log in, bypass a paywall or solve a CAPTCHA to reach content.
- **Who we are.** Requests identify as `open-navigator`. We don't spoof a browser or rotate proxies to get past a
  block. Retrying outside our VPN (see [Scraping with the VPN on](./scrape-vpn-direct-egress.md)) sends the request
  from our ordinary address, which is not disguise. A 403 that still fails outside the VPN is final. A headless
  browser is not disguise either (owner, 2026-12-13, #3455), as long as its user agent names `open-navigator`, it
  fetches slowly one request at a time, and it stops at any bot check, CAPTCHA or login rather than passing it.
- **Slow down when asked.** A 429 ("too many requests") means back off, honouring `Retry-After` when sent. It is not
  a reason to retry from elsewhere.
- **Terms and robots.txt.** Where a site's terms forbid automated collection, we cite or link instead. Job boards are
  an example (#1019), and CivicSearch's terms are respected as noted in its pipeline docs. A government's own
  public meetings are the exception: agendas, minutes, video and captions on Granicus, Legistar, CivicClerk,
  CivicPlus Agenda Center, IQM2, Swagit, CivicWeb, eScribe, PrimeGov, BoardDocs, BoardBook, eBoard, PowerDMS,
  Municode Meetings, Cablecast, NovusAGENDA, SuiteOne, Town Hall Streams, and that government's YouTube, Vimeo, BoxCast or Zoom archive are
  read like a government YouTube channel (`AGENTS.md`). A vendor robots.txt that lets in only named search
  engines does not stop that read. We still identify as `open-navigator`, and a 403 or 429 still means stop or
  back off. American Sentiment, ProphecyGov and other hosts whose terms forbid competitors' use stay unfetched.
  ParentSquare is read more narrowly (owner, 2026-12-18, #4681): only the public, no-sign-in agenda and minutes files of
  a school board's meetings, linked from the district's own page; never messages, posts, directories or anything that
  names a student. A no from the district or ParentSquare stops the read.
- **Facebook meetings, saved by a person (owner, 2026-12-13, #3465).** Many towns post their meetings only on
  Facebook. A person may save such a public government meeting one video at a time, for public-interest civic
  reporting, with the tool in [Facebook meeting downloader](./facebook-meeting-downloader.md). It runs logged off,
  names `open-navigator`, takes one public video link at a time and stops at a login wall, bot check, 403 or 429. We
  never crawl Facebook or loop the tool over a list.
- **YouTube sign-in cookies (owner, 2026-12-13, #3483).** YouTube now answers many government meeting videos with
  "Please sign in". For government meeting channels and videos only, our YouTube tools may send a cookies file that a
  person exported from their own browser after signing in by hand. It is the one exception to "we never log in" and
  "we stop at a bot check". A person refreshes the file when it goes stale; no tool types a password, creates an
  account or solves a CAPTCHA. The file is a signed-in Google session, so it stays on this machine and is never
  committed, logged, uploaded or pasted into any agent, chat or cloud service. Requests stay slow, one at a time and
  through the VPN guard, and a 403 or 429 still means back off, then stop. YouTube can suspend the signed-in account,
  so a separate Google account is safer than a personal one.
- **Public laws (#2328).** Enacted law is public: a government's codified code, ordinances, resolutions and
  official zoning map. The text of law can't be copyrighted in the US (*Georgia v. Public.Resource.Org*, 2020, the
  government edicts doctrine; *Veeck v. SBCCI*, 5th Cir. 2002, for model codes enacted as local law). We read it
  politely from the government's site or a code publisher's, even where the publisher's terms are silent or
  restrictive. We identify as `open-navigator`, send one request at a time per host at least 2 seconds apart, fetch
  only the chapters a feature needs, keep the URL and date, take the law's text and not the publisher's annotations,
  and never train a model on it. A bot check, CAPTCHA, login, 403 or 429 still means stop; we never pass a bot check.
  What each publisher's robots.txt and front door said on 7 Dec 2026 is in
  [Code publishers and zoning sources](./code-publishers-and-zoning-sources.md).
- **Keep the source.** Every scraped record keeps its URL and the date fetched.

## AI tagging and extraction

Models (Gemini meeting analysis, the Jev classifier, Claude) tag what was said: topic, stance, outcome, the bill or
company named. They don't infer who a person is beyond the record, or their health, religion, ethnicity, motives or
politics beyond the stance they stated. Prompts that would ask for such inferences don't pass review. Speaker names
in served data stay "First L." unless the person claims their comment and chooses otherwise.

## Contact

- **Private people** are never emailed, texted or called unless they asked us to. A resident reaches us through
  "Is this you?" on their quote ([People in meetings](./people-claim-and-privacy.md)).
- **Officials** are contacted only at the official address on their government's page, by the owner. Nothing is sent
  automatically.
- **Bulk email** follows CAN-SPAM: an honest sender and subject, a postal address, and a working opt-out honoured
  within 10 business days.

## Our users' data

- **Minimize.** We collect only what a feature needs and say why. Local taxes are looked up from a ZIP, city or
  county ([Contact form privacy](./contact-form-privacy.md) is the model).
- **Finding a town never asks for a street address (owner, 2026-12-17, #4306).** We don't ask for, or store, the address
  of a reader who isn't donating. The home box, the town picker, Settings and the tax steps take a ZIP, a city or a
  county, and an address typed there anyway is not sent to the geocoder. A donor's address is asked for by the payment
  company, not by us.
- **What a reader types finds the place and is dropped (#4258).** The browser keeps only the state, county, city and kind of
  place (`savedPlace`). The geocoder's query is masked in the access log and in traces.
- **Parcel owner names are not served (#4351).** `bronze.bronze_addresses` keeps the county's owner field locally. No API route reads it, and the copy to the hosted database leaves that table out even when it is named.
- **No page asks a reader for a street address (owner, 2026-12-17, #4340).** This replaces #4312, which let `/who-governs`
  and `/near-home` ask. Both take a ZIP code or the device's location, and `POST /api/governing-body` and
  `POST /api/near-home` refuse a body that holds an address. When the city limits split a ZIP, the reader picks the side.
  Two places have been allowed since: the search on Maps (2026-12-29) and the box on `/near-home` (2027-01-02), both described here. A form may still ask for a public place's address, such as where a
  service in an obituary is held.
- **`/near-home` finds your block from an address or the nearest intersection (owner, 2027-01-02, #6107).** The owner asked
  for it because few people can name their Census block. It changes #4340 for this page only.
  - Nothing is sent while the reader types. "Find my block" sends the text once, in the body of `POST /api/near-home/find`, and the page
    says that the Census Bureau looks it up and we don't keep it.
  - We pass it to the U.S. Census Geocoder, then ask the Bureau's map service for the outline and streets of that block, or of the
    blocks at that corner. The text, the point and the block are in no log, trace, cache, storage of ours or analytics.
  - The answer holds the address's point as well as the block (owner, 2027-01-02: "i want to know how close this is to my house"). It goes
    back to the reader who typed it and to nobody else, with `Cache-Control: no-store`. The page puts the home on its maps, works out
    the distances in the browser, and sends the point once more in the body of `POST /api/near-home`, like a device's location.
  - **A reader can save their home, in their own browser only** (owner, 2027-01-02). Nothing is saved until they press "Save my home".
    The address, its point and its block go in that browser's storage, under their account or "signed out", and never to us. The page
    says so first, and that others could see it on a shared computer. It is not shown after sign-out, and "Remove my home" deletes it.
  - To draw the map, the reader's browser asks OpenStreetMap for the street pictures of that area.
    `POST /api/near-home` itself still refuses a body with an address.
- **The block map on `/near-home` asks the Census Bureau from the reader's browser (#5965).** A reader who looks up a ZIP code
  can tap their Census block on a map. To draw it, their browser asks the Census Bureau's map service for that ZIP code's outline,
  its Census tracts and the blocks of the tract the reader presses, so the Bureau sees the ZIP code, that tract and the reader's
  network address. Our own `POST /api/near-home/areas` gives the areas' names, with the ZIP code in the body (#6098). The
  map's street pictures come from OpenStreetMap, which sees the area too. Tapping a block sends nothing. "This is my block" sends
  a point the Census gives inside that block, never where the reader tapped, in the body of `POST /api/near-home`, where it is
  used once like a device's location. We keep neither the block nor the point.
- **Maps can pin a street address (owner, 2026-12-29, #5639).** The owner asked to keep the old map's search by address, on
  every Maps view. The reader decides to use it:
  - Nothing is sent while an address is being typed. Enter or "Find this address" sends it once, in the body of
    `POST /api/geocode/address`, and the box says first that the Census Bureau looks it up and we don't keep it.
  - We pass it to the U.S. Census Geocoder and answer with `Cache-Control: no-store`. It is in no log, trace, cache or error:
    a failure is logged by its kind only, and `httpx`'s own request lines are off because they would hold it.
  - The pin lives in the page's memory. The web address says only that there is one (`pin=1`), and no analytics event, storage
    or saved place gets it. The box the map asks its places for is rounded outward to about a kilometer.
  - The card beside the map shows the address and nothing about it. We never show an owner, a value or a tax record: that would
    tie a person to a home.
  - `/who-governs`, the home box and the town picker still take a ZIP code or the device's location only.
- **A location is used for one answer and dropped (#4312, #4216).** The browser asks for it only when the reader presses the
  button, rounds it to about 11 meters and sends it in a request body. We pass it to the U.S. Census Geocoder, answer once
  and keep nothing: not the point, its block or its block group. The reader is shown their own tract and block (#5562). Distances are rounded to a tenth of a mile, and a decision is listed
  without the address it is about. If a
  reader then chooses "Save as My block", only its Census block group is saved, an area of about 600 to 3,000
  people, in `user_neighborhood`. It is never counted in public, logged or sent to analytics. "Stop following" clears it
  at once, and deleting the account removes the row. An
  error's text can hold the point (the Census link is in it), so only the error's type is logged or traced;
  `tests/test_api_governing_body_244.py` and `tests/test_api_near_home_4216.py` fail if a point reaches a log or a span.
- **Keep it short.** Data is kept only as long as the feature needs it, then deleted.
- **Never sell or share** users' data.
- **Delete on request.** A user can delete their account and what they saved. State privacy laws (California's
  CCPA/CPRA, Virginia, Colorado, Connecticut and others) give these rights to their residents; we give them to everyone.
- **Logs.** We don't log emails, tokens, exact locations or chat text next to a user's identity. Telemetry records
  kinds and counts, not people.
- **Sign-in (OAuth) logs.** The routes in `api/routes/auth.py` log the provider, the step and its outcome (an HTTP
  status, "access token received", "could not retrieve user info"). They never log tokens or any part of one,
  client or app secrets, request or response bodies and headers, names, email addresses, provider user IDs, or an
  exception's message (only its type). `tests/test_oauth_log_redaction.py` fails if any of these reaches the log
  (#1582).

## Correction and removal

Anyone shown on the site can ask us to correct, hide or remove how we show them (#1064). We honour a removal request
even without full verification when the risk to the person is plausible. A public "Corrections and removals" page
explains how.

## How it's enforced

- `AGENTS.md` makes these rules binding on every coding agent. Where a task conflicts with them, the agent stops and
  asks the owner.
- The review rubric blocks a PR that breaks them.
- Known gaps are filed as issues rather than left in notes. The first is that site scrapers retry a 429 outside the
  VPN rather than backing off ([#1081](https://github.com/getcommunityone/open-navigator/issues/1081)).
