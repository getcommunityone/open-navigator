---
title: Education section proposal
description: A proposal for a section of its own for school boards and education, reached from the header, with the data it reads and the student privacy rules it keeps (#1871). The owner picks a direction before any build.
---

# Education section proposal

Issue [#1871](https://github.com/getcommunityone/open-navigator/issues/1871). From the owner, 4 December 2026:
"education is so big we should probably have a whole very different section for that like civic search".

**Status: proposal.** Nothing here is built. The owner picks one of the directions below before any build starts, and
the pick is written at the end of this page with its date.

## Why a section of its own

- **It is the largest topic.** "Education, schools, students" came up in 1,802 meetings in 2026 nationally and 5,501
  in 2025 (the counts in #1871). These are plain sizes, not trends (`CLAUDE.md`, "Trends are shares").
- **It doesn't fit the topic-story shape.** A topic story asks one question across the country (where did the public
  take sides on data centers?). Education is many questions at once: budgets and levies, school buildings and
  closures, curriculum and library books, safety, staffing and pay. Its governing bodies are also different: school
  boards of school districts, not city councils.
- **It is held out of the header today.** `ROW_EXCLUDED_TOPICS` in `web_app/src/utils/hotTopics.ts` leaves
  `education-schools-students` out of the header's topic row. Since #3011, `int_school_board_recording` also holds
  school board recordings out of the data center, topic and comment marts, to keep students out of served quotes.

## What it would show

One page per scope (the nation, a state, a school district), answering one question first, the way a neighbour
would ask it: **what is my school board deciding?**

1. **Coming up.** The district's next board meetings and their agenda items, from agenda text we already read
   (`bronze_meeting_document_text`, #2010). Only upcoming items (the home card's rule, #3316).
2. **Decided.** Recent board votes and outcomes, from meeting readings where a reading exists.
3. **Topics within education.** A short list of sub-topics (budget and levies, buildings and closures, curriculum and
   books, safety, staffing and pay), each with its plain meeting count for the scope. A comparison between districts or
   years uses the share of recorded meetings and the 20-meeting floor (`CLAUDE.md`), or isn't shown.
4. **The district.** Name, the counties and towns it serves, its schools (count from NCES), and links to its own site
   and meeting archive.

Not in the first build: a national education map. One measure on one map comes later, once the share of recorded
meetings is published for school districts (`AGENTS.md`, "UX: simple first").

## How it is reached

| Option | Header | What changes |
|---|---|---|
| **A. Its own header item (recommended)** | **Your town · Data stories · Schools · How it works** | A fourth task-named item, `/schools`. The owner's ask is a "whole very different section", and a header item is where a section lives. It reopens the three-item decision (#1880, `top-navigation-decision.md`) for one item with a clear task. |
| B. A tab on the town page | unchanged | "Schools" beside the town's own sections, for the district(s) serving the town. Smallest change, but a district rarely matches one town, and a reader can't browse districts. |
| C. A data story | unchanged | One story under Data stories. Fits the existing shape, but that is the shape the owner said education doesn't fit. |

Route proposal for A: `/schools` (national), `/schools/:state_code`, `/schools/:state_code/:district_id`, where
`district_id` is the `jurisdiction_id` of a `school_district` row in `public.jurisdictions`. URL parameters carry the
scope, so the scope label matches the filter (`web_app/CLAUDE.md`).

## Data it reads

All of it is already in the pipeline or named in the data sources; no new crawl is needed for a first build.

| Need | Source in the repository |
|---|---|
| The districts | `public.jurisdictions` rows with `jurisdiction_type = 'school_district'` (Census school district geoids) |
| Their schools | NCES CCD school directory, `stg_schools__org` (`bronze_schools_nces`, about 102,000 schools, with `leaid`) |
| District ↔ town | Not held yet: a crosswalk from district geoids to the counties and towns they serve is new work (Census school district boundaries), named here so it gets its own issue if the owner picks a build |
| Board recordings | `int_school_board_recording` (#3011): the rule that already finds school board recordings |
| Agendas | `bronze_meeting_document_text` via `event_meeting_document` (#2010, #2026) |
| Meeting text | `topic_transcript_link` for the education topic, with the student-event and first-name rules (#2021) |
| School board meetings elsewhere | CivicSearch's school board platform, the example the owner named (`web_docs/docs/data-sources/citations.md`, "CivicSearch (School Board Meeting Platform)"). Used only within its terms; where they forbid reuse, we link, not copy. |

The section reads `public` only. A new served model (for example `school_board_meeting`) would get its primary key and
foreign keys in `schema.yml` (`CLAUDE.md`, "Keys") and a contract issue before it is built.

## Privacy: students and minors

School board meetings discuss children more than any other body we read. Every rule in
[Privacy and data ethics](privacy-and-data-ethics.md) applies, and this section adds nothing that loosens them:

- **Never name, quote or tag a student** (`AGENTS.md`, "Minors and students"; FERPA). A passage that names a student is
  not served.
- **Student events serve nothing.** Banquets, graduations, awards and the rest of the #2021 list count as no meeting.
- **Private speakers show as "First L."**, and in a school district's passages a lone first name is removed too
  (#2021), since a speaker there may be a student.
- **No quotes in the first build.** The first build shows agenda items, votes and counts, not public comment quotes.
  Quotes come later only once `int_school_board_recording`'s hold-out is replaced by a served path that keeps the rules
  above, with its own review.
- **No voiceprints** of anyone at a school board meeting other than elected and appointed officials (#3559).
- **No accounts under 13** (COPPA); the section needs no account.

## Questions for the owner

1. Header item (A), town tab (B) or data story (C)?
2. Does the first build start in one state (Alabama, where the meeting readings started) or nationally?
3. CivicSearch's school data: link out only, or ask CivicSearch for permission to reuse?

## Decision

**Option B, a tab on the town page (owner, 2026-12-15).** Education appears as a "Schools" tab beside the town's own
sections, for the school district or districts that serve the town. The header stays at three items, so the
three-item decision (#1880, `top-navigation-decision.md`) stands. The route proposal for A above is not used. The tab
reads its scope from the town page's own URL.

Still open, to be answered before the first build: question 2 (one state first or national) and question 3
(CivicSearch's school data: link out only, or ask permission to reuse).
