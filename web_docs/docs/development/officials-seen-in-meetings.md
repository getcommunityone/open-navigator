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
- **Mart `body_member_seen` (built 2026-12-16, #2482):** one row per jurisdiction × body × member, from
  `stg_bronze_meeting_attendance`. PK `body_member_seen_id` = md5(`jurisdiction_id` | `body_name` | `member_name_key`);
  the composite (`jurisdiction_id`, `body_name`, `member_name_key`) is also unique. Columns: `state_code`, `state`,
  `member_name` and `title` (both from the latest meeting), `first_seen` date, `last_seen` date and `meeting_count`
  integer. FK `jurisdiction_id` → `jurisdictions`. It stays in gold for now: it joins `public` (the `publish_public_serving` list and a data contract) only after the hand check on real minutes below.
  - **meeting_id mapping:** the attendance `meeting_id` is matched to `meeting_body` by any of its ids
    (`meeting_body_id`, `video_id`, `platform_meeting_id`, `event_meeting_id`). That gives the jurisdiction, the body
    (`governing_body.body_name`) and `meeting_date`. A meeting with no match is left out, so the loader's batch run must
    use one of those ids.
  - It is evidence of attendance only: `body_membership` and `contact_official` are unchanged.

## Loading (built 2026-12-16)

`write_attendance` upserts one meeting's rows into `bronze.bronze_meeting_attendance` (it creates the table when it is
missing), keeping `source_url` and `fetched_at` on every row. `members_for_meeting(minutes, transcript)` merges a
meeting's two sources into one row per member: the minutes win, because they print the full name, and a roll-call
surname that matches the last word of a minutes name is the same member, not a new row.

The command reads only the files it is given, so it never touches the network (finding and fetching minutes follows
the AGENTS.md scraping rules, separately). It is a dry run that prints JSON lines unless `--write` is passed:

```bash
python -m ingestion.meetings.attendance --meeting-id <id> --minutes minutes.txt --transcript transcript.txt
python -m ingestion.meetings.attendance --meeting-id <id> --minutes minutes.txt --source-url <url> --write
```

## Still to do

- A batch run over the meetings whose minutes or transcripts are already saved, choosing each meeting's `meeting_id`.
  This needs the warehouse and the saved files.
- `last_seen` on `contact_official` or `body_membership` ("seen at the [date]
  meeting").
- A hand check on a sample of real minutes before the mart serves anything.
