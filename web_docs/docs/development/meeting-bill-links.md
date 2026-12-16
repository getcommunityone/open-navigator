---
title: How meetings are linked to state bills
description: The decision and rule behind meeting_bill_link (#1314, porting #1072's draft), and where the links show (#1072) — a meeting is tied to a state bill only when its transcript, a decision, its agenda or minutes, or the AI analysis writes the bill's number, in the same state — with the counts by method and what is left out.
---

# How meetings are linked to state bills

**Issue:** [#1314](https://github.com/getcommunityone/open-navigator/issues/1314) (ports the draft in
[#1072](https://github.com/getcommunityone/open-navigator/issues/1072)) · **Epic:**
[#1300](https://github.com/getcommunityone/open-navigator/issues/1300)

## Decision

A meeting is linked to a state bill **only when a record of that meeting writes the bill's number**, and the bill is in
the **same state**. No fuzzy title match, no "same topic, same time" guess, no LLM. A wrong link would put words in a
council's mouth about a bill it never discussed, so we take fewer links over unproven ones.

The evidence, strongest first (`match_method`):

| Method | Where the number is written | Rows (27 Nov 2026) |
|---|---|---|
| `transcript` | Said in the meeting (the caption transcript, `event_documents`) | 14,186 |
| `decision` | A decision's own headline or statement (`event_decision`) | 7 |
| `minutes` | The meeting's minutes (`event_meeting_document`) | 46 |
| `agenda` | The meeting's agenda (`event_meeting_document`) | 101 |
| `analysis` | The AI analysis's legislation number (`event_policy_bill.official_number`) | 13 |

In all: 14,353 links, 7,718 meetings, 7,174 distinct bills. 56 links are found by more than one method. `match_methods`
lists every method; `match_method` is the strongest.

A decision that cites "state law" or "the Code" without a bill number is **not** a link: there is no evidence of which
bill. A bill title said in a meeting is not matched either. OpenStates titles are long formal descriptions that are
rarely said word for word, and a trial over the topic bills' shorter titles was too slow to run on every build for the
few hits it could give. Both can come back with their own evidence rule.

## The rule

- **Forms read:** "HB 288", "H.B. 288", "House Bill 288", "SB 79", "S.B. 79", "Senate Bill 79", "AB 5" / "Assembly
  Bill 5", "HF 12" / "House File 12", "SF 3" / "Senate File 3", "LB 7" / "Legislative Bill 7", with an optional "No."
  Bare one-letter forms ("H 12") are skipped as too ambiguous in speech.
- **Kinds:** each reference and each OpenStates identifier becomes (kind, number): H, S, A, HF, SF, LB. "House Bill 12"
  finds "H 12" in Massachusetts and "HF 12" in Minnesota; "House File 12" only finds HF bills.
- **Session:** if a four-digit year (1990 through the meeting year) or "last year" / "this year" appears within a few
  words of the bill reference ([#1598](https://github.com/getcommunityone/open-navigator/issues/1598)) — up to 80
  characters before the reference in the same clause (ignoring other bill numbers, dollar amounts and fiscal-year
  mentions) or immediately qualifying it after (e.g. "HB 445 (2025)", "HB 445 of 2025") — match only a session covering
  that year (annual session of that year, or biennial session whose span includes it) and drop the link if `bills` has
  no match for that year. Otherwise fall back to the meeting year's session, else the year before (two-year sessions);
  a regular session beats a special one. No bill, no row.
- **Evidence:** `match_text` is a verbatim excerpt of that record with the reference in `<mark>`. A row without one is
  dropped. `start_seconds` is the caption cue where it was said, and `url` opens the recording at that moment, the
  decision page or the document.
- **Grain and keys:** one row per (`meeting_key`, `bill_uid`). `meeting_key` is the recording's `video_id`, or
  `doc:<event_meeting_document_id>` for an agenda or minutes with no recording. PK `meeting_bill_link_id` =
  md5(meeting_key | bill_uid); FKs to `bills`, `event_meeting` and `event_meeting_document`, enforced.

## Where it shows

The story screen **What happened next** counts "meetings that named one of the topic's state bills": a link whose bill is
in `topic_legislation_bill` for the topic, in the scope. A meeting about data centers that also names a firefighter or
cannabis bill does not count for data centers. National counts: water fluoridation 5 meetings (3 bills, for example Fort
Worth, TX, on SB 2653), data centers 24 meetings (20 bills). Georgia fluoridation and Virginia data centers have none.

### Bill and meeting pages (#1072)

[#1072](https://github.com/getcommunityone/open-navigator/issues/1072) puts the same links on the pages people open:

- **Bill page** (`/bill/:billId`): **Discussed at meetings**, newest first. Each row has the place, the date, the
  verbatim excerpt with the bill's number marked, and a link: our meeting page at that moment when the meeting is
  analyzed, otherwise the recording at that moment or the agenda/minutes document. No links: "No recorded meeting has
  named this bill yet."
- **Meeting page** (`/meetings/:id`): **Bills mentioned**, the bills named in the recording, a decision, the agenda or
  the minutes of that meeting, one row per bill, each linking to its bill page.
- **Decision page** (`/decisions/:id`): **Bills mentioned at this meeting**, the bills named in the decision's
  recording. It is hidden when there are none. The label says "at this meeting" because the link is to the meeting,
  not to that one decision.

Links point at `/bill/<bill_uid>`. The bill page now also accepts a `bill_uid`, because "HB 445" alone exists in every
session and the old `/bill/AL-HB 445` form opens the session with the latest action.

| Endpoint | Returns |
|---|---|
| `GET /api/bills/{bill_uid}/meetings?limit=50` | `{bill_uid, available, total, meetings[]}`, newest first; `total` counts all links |
| `GET /api/meetings/{video_id}/bills` | `{available, total, bills[]}` for one recording, sorted HB 2, HB 10, SB 3 |
| `GET /api/meeting/{event_meeting_id}/bills` | The same for an analyzed meeting, adding its agenda and minutes |

Each row carries `match_text`, `match_method`, `match_methods`, `start_seconds` and `url` from the mart.
`match_text` is meeting text, so it goes through the serve-time name redaction (#1468). When `meeting_bill_link` is not
published on a database the response says `available: false`, and the page says the links aren't available rather than
"none".

Counts on the local warehouse (30 Nov 2026):

| Scope | Links | Meetings | Bills | On an analyzed meeting page |
|---|---|---|---|---|
| National | 14,353 | 7,718 | 7,174 | 537 |
| Alabama | 135 | 106 | 99 | 33 |

Spot check by eye, Alabama, 2026 meetings:

- Montgomery (6 April) on SB 310, "City of Montgomery; municipal occupational tax": right bill.
- Clay (15 April) on SB 197, statewide food truck health and fire inspections, said in a fire service update: right bill.
- Auburn (20 May) on HB 445: fixed by [#1598](https://github.com/getcommunityone/open-navigator/issues/1598). The
  speaker says "in 2025, the Alabama legislature passed House Bill 445, which authorized the ABC board" (hemp retail).
  The cited-year rule picks the 2025 regular session's HB 445 (`29a76a8811b4db7abc109a47de8e96a2`, cannabinoids/hemp)
  instead of the 2026 session's HB 445 (income tax). Across the 14,248 links in the local warehouse on 5 Dec 2026,
  1,059 carried a cited year: 569 stayed on the same bill, 351 switched to the cited session's bill, and 139 were
  dropped because that session's bill was absent from `bills` (490 existing links changed).

**Neon:** `meeting_bill_link` (~14 MB) is on the Neon allow-list (`CIVIC_SERVING`), so the meeting and decision pages
show the bills in production. The raw `bills` table is not mirrored (`NON_SERVING`, ~0.6 GB), so the bill page itself
does not open on Neon yet ([#1599](https://github.com/getcommunityone/open-navigator/issues/1599)).

**15 Dec 2026, first part of #1599:** `GET /api/bills/{bill_id}` now reads `bills`, and when that table isn't published
it reads `bill_serving` (`api.routes.bills_neon.fetch_bill_row`): one row per `bill_uid`, with the columns the page
reads (`identifier`, `title`, `classification`, `latest_action_description`, `latest_action_date`, `session_identifier`,
`session_name`, `jurisdiction_id`, `state_code`). A bill not in it answers 404, as before. Still to do: the dbt model
`bill_serving` (every `bill_uid` in `meeting_bill_link` and `topic_legislation_bill`; primary key `bill_uid`, foreign
key to `bills`), adding it to the Neon allow-list, and its size on Neon.

## Known limits

- When a speaker discusses an older bill **without** naming a year within a few words of the bill number (for example
  naming the year in an earlier sentence), the meeting-year fallback can still pick the current session's bill. The
  excerpt shows the speaker's words, so a reader can tell.
- Only the first mention of a given `(kind, number)` in a record is inspected for a cited year; if a speaker names a
  bill without a year first and adds the year on a later mention, the meeting-year fallback applies.
- `analysis` links (`event_policy_bill`) carry only the bill number and title without transcript context, so they rely
  on the meeting-year rule.
- The build reads every transcript that mentions a bill form; it took about 17 minutes on the local warehouse.
