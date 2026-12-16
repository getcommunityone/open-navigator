---
title: Officials seen in meetings
description: How we tell who is serving now from meeting roll calls and minutes attendance lists (#2482), by rules in code, keeping only names said with an official title.
sidebar_label: Officials seen in meetings
---

# Officials seen in meetings

Issue: [#2482](https://github.com/getcommunityone/open-navigator/issues/2482), refs #2363. Owner, 2026-12-08: "can't
we rationalize across meetings". Rosters go stale. Meetings show who is serving right now, because the clerk calls the
roll and the minutes list who was present.

## What we read

The extractor is `ingestion.meetings.attendance` (built 2026-12-15). It uses regular expressions only: no model, no
network.

| Source | What it reads | Example |
|---|---|---|
| Minutes (`source = 'minutes'`) | The `Present` list only. `Absent`, `Staff present` and `Also present` are skipped. A title carries over to the names after it until the next title. | "Present: Mayor Ann Cole, Council Members Bo Diaz, Cy Ford and Dee O'Hara" gives a mayor and three council members |
| Transcripts (`source = 'transcript'`) | A title and name the clerk calls, followed by "here" or "present" | "Councilmember Casey? >> Here." |

Titles are mapped to one stored form: Mayor, Vice Mayor, Mayor Pro Tem, Deputy Mayor, Chair, Vice Chair, President,
Vice President, Council Member, Alder, Commissioner, Supervisor, Select Board Member, Trustee, Board Member, Director,
Legislator and Freeholder.

## Privacy

A name is kept **only when it is said with an official title** (AGENTS.md "Privacy and data ethics"). The extractor
never returns:
- a name in an attendance list with no title;
- a self-introduced speaker ("My name is …");
- a plain mention ("I spoke with Commissioner Smith").

So nothing here can make a private resident an official. Staff lists are skipped.

## Tables

- **Bronze `bronze.bronze_meeting_attendance`** (the issue first named it `bronze_meeting_roll_call`; that name went to
  the roll-call votes of #3299, `ingestion.meetings.roll_call`, on 2026-12-15): one row per meeting × named member. PK (`meeting_id`,
  `member_name_key`). Columns: `member_name`, `title`, `source`, `matched_text`, `char_offset` and
  `extractor_version` (`attendance_v1`). The extractor returns these rows without `meeting_id`; the loader adds it.
- **Mart `body_member_seen`:** one row per jurisdiction × body × member. PK (`jurisdiction_id`, `body_name`,
  `member_name_key`). Columns: `first_seen` date, `last_seen` date and `meeting_count`. FK `jurisdiction_id` →
  `jurisdictions`.

## Still to do

- The loader that runs the extractor over minutes files and transcripts and writes the bronze table. This needs the
  warehouse.
- The `body_member_seen` mart in dbt, and `last_seen` on `contact_official` or `body_membership` ("seen at the [date]
  meeting").
- A hand check on a sample of real minutes before the mart serves anything.
