---
title: Reader reports
description: How a reader reports a mistake on a summary, a transcript, a decision, a page or a chat answer, what we keep, and who can read it (#4284).
sidebar_label: Reader reports
---

# Reader reports

Issue: [#4284](https://github.com/getcommunityone/open-navigator/issues/4284) (story READ-15.1, and the chat part of
READ-15.2). The review queue is [#4289](https://github.com/getcommunityone/open-navigator/issues/4289) (READ-15.4).

Much of what we show was written by a computer from a recording, so some of it is wrong. Readers notice first. "Report a
mistake" lets them say so where they see it, without an account.

## Where the button is

| Place | What the report is about (`record_type`) | `record_id` |
|---|---|---|
| Under a meeting's summary | `meeting_summary` | our meeting id, `openpublica:<id>` for Open Publica's summary, or `video:<id>` for a recording we only have a headline for |
| Under a transcript, on every page that plays one | `transcript` | `video:<id>`, or `openpublica:<id>` for their transcript |
| Under each quote on [What people are talking about](what-people-say-page.md) (#5567) | `transcript` | the quote's `meeting_reading_side_id`. The form asks about "this quote", and has "The speaker wasn't on this side", kept as `not_in_sources` |
| In the note under a decision, beside Details | `decision` | `event_decision_id` |
| Under each chat answer | `chat_answer` | none; the report keeps the answer itself |
| In the footer of every page, on computers (#6028) | `page` | none |

The welcome message and error messages in the chat have no button: there is no answer to report. "I found nothing" has
one, because that can be wrong too. Answers saved in a
reader's browser before this shipped have none either.

The reader picks what is wrong, can add a note, and sends it. "Something else" needs a note. Someone whose own details are
shown is pointed to [Corrections and removals](https://www.communityone.com/corrections), which can hide them.

The component is `web_app/src/components/ReportMistake.tsx`. To add it to a new kind of record, give it a `recordType` and
a `recordId`; the choices for each kind are in `REPORT_CHOICES`.

## What we keep

`POST /api/reports` writes one row to `error_report` (migration 131, `api/models.py`). One row is one distinct report that
is still waiting. The same report sent again adds one to `report_count`.

- **About the mistake:** the kind of record, its id, the kind of mistake, the state and place, and the note.
- **The page:** its path and its scope (`state`, `city`, `county`, `scope`, `screen`). The browser drops the rest of the
  address before sending, and the server drops it again, because it can hold what someone typed.
- **For a chat answer:** the question, the answer, the sources, the model and the prompt version. The form says so first.
  The answer is kept nowhere else, so without this a reviewer couldn't see what was wrong.

**Nothing about who sent it is kept:** no account, no address, no IP, no email. Email addresses and phone numbers are taken
out of the note, the place, the question and the answer before they are stored. The log has the kind of record and the kind
of mistake, never the words.

The table is never served, never copied to the public site's tables, and `public_reader` can't read it. It is in the same
private-table lists as `newsletter_signup`.

## Limits

- 3 reports a minute from one address, after the first 5.
- 3,000 new reports a day in all, so one address can't use up everyone's day. After that the reader is told it wasn't
  saved. A repeat still counts.
- At most two links in a note, and 2,000 characters.

## What a failure looks like

The page says "Your report is saved" only after the server has stored it. If it wasn't, the form stays open with the
reader's words in it and says so. Until migration 131 is applied to a database, every report there ends this way.

## Checking reports

[#4289](https://github.com/getcommunityone/open-navigator/issues/4289). A local admin MCP server, so Claude can read the
waiting reports with the owner:

```bash
claude mcp add --scope user reader-reports -- "$PWD/.venv/bin/python" -m navigator_mcp.reader_reports_admin
.venv/bin/python -m navigator_mcp.reader_reports_admin --check
```

Then ask Claude to "check the reader reports".

| Tool | What it does |
|---|---|
| `report_queue` | Lists waiting reports: privacy first, then the most repeated, then the oldest. `status=confirmed` lists the ones found right and not fixed yet |
| `report_decide` | Marks one `confirmed`, `fixed`, `rejected` or `duplicate`, with a reason |
| `report_counts` | Counts waiting, confirmed, fixed and closed reports by kind of record, with the oldest one's date |

**These rules are in code** (`ingestion.reader_reports.review`), not only in the prompt:

- What a reader typed is always marked as a stranger's words.
- Confirming gives a draft GitHub issue. It has the page, the record and the kind of mistake, and never the reader's
  note, their question or the chat's answer, because the repository is public.
- A privacy report can't be turned down without the owner's answer.
- A closed report can't be reopened, and it is deleted 180 days after its review.

The code can't prove who is typing in the chat, so keep the permission prompt on for `report_decide`.

The tool reads the local database. To check the live site's reports, set `READER_REPORTS_DATABASE_URL` to that database.

A confirmed chat report is a ready-made test for the chat: it has the question, the wrong answer, the sources, the model
and the prompt version. There is no chat test set yet, so nothing is copied automatically.

## Not built yet

- Replies to a reader, and a "Corrected on" date on a record (READ-15.4). The form asks for no email until then.
- The button on quote and speaker cards, and hiding an item at once after a privacy report (READ-15.3).

The count of saved reports is the `report_mistake` event in [Analytics events](./analytics-events.md).
