---
sidebar_position: 47
title: Dated meeting sources (history and re-finding)
description: How each government's meeting sources are dated with effective dates, closed when a portal moves, and re-found by a re-survey.
---

# Dated meeting sources

Issue #1824 (follows #442 and #394). Where a government publishes its meetings changes, for
example Tuscaloosa moving from SuiteOne to CivicClerk. The old source is kept and closed with an
end date, and the new one is opened with a start date. Nothing is deleted, and meeting documents
already landed (old SuiteOne agendas included) stay on the site.

## The table

`bronze.bronze_jurisdiction_meeting_source_history`, one row per government, platform and URL.
Primary key `meeting_source_id` = md5(`jurisdiction_id|platform|url`).

| Column | Meaning |
| --- | --- |
| `first_seen_at` | When we first recorded the source (not when the government began using it). |
| `last_ok_at` | The last read that worked. |
| `last_checked_at` | The last read, whatever its outcome. |
| `last_status` | `ok`, `moved`, `blocked`, `empty` or `error`. Null before the first read. |
| `ended_at`, `end_reason` | Set when the source stops being used. Null while current. |
| `found_on` | The page that linked it, or `registered` / `owner` for a hand-entered source. |

The survey's current table, `bronze_jurisdiction_meeting_source`, is unchanged and still rewritten
per government on each run. The history is written alongside it.

## How a source is dated

1. **A read records its outcome** on the row it used (`scrapers.platforms.run`).
   A redirect to the vendor's home page or to another host, a 404 or a 410 is `moved`.
   A 403, a 429 or a robots.txt refusal is `blocked`. Neither is retried
   (AGENTS.md: a 403 or 429 means stop). A source with no reader (SuiteOne) gets one polite probe.
2. **A moved or blocked source queues a re-survey.** The run logs the exact command and lists the
   government under `resurvey` in its report.
3. **The re-survey** (`python -m scrapers.discovery.survey_meeting_sources --jurisdiction-id <id> --apply`)
   reads the government's own site. The survey's existing rule gates every new row: the government's
   own site links the source, or the vendor page names the government and its state. A 403 on the
   government's own site is recorded and left alone, as before.
4. **The survey dates the result.** New sources are opened with `first_seen_at`. Open rows marked
   `moved` are closed (`ended_at`, `end_reason = 'moved'`); open rows marked `blocked` are closed
   only when the government's site no longer links them. A closed row is never reopened
   automatically, because a government's site often still links its dead portal. If a government
   returns to an old portal, reopen it by hand and say why in the issue.

## Seeding Tuscaloosa

```bash
python -m scrapers.discovery.meeting_source_history --seed            # dry run
python -m scrapers.discovery.meeting_source_history --seed --apply
```

Idempotent: the seed fills only empty columns and never overwrites what a read or survey recorded.

- SuiteOne `https://tuscaloosaal.suiteonemedia.com`: closed as of 2026-11-15, `end_reason = 'moved'`
  (the portal redirects to the vendor's home page, which answers 403).
- CivicClerk `https://tuscaloosaal.portal.civicclerk.com/`: opened, found by the owner on 2026-12-04.

## Reading a government's current sources

```bash
python -m scrapers.platforms.run --jurisdiction-id tuscaloosa_0177256          # dry run
python -m scrapers.platforms.run --jurisdiction-id tuscaloosa_0177256 --apply
```

This reads the sources with `ended_at is null`. With `--legistar-client`, `--granicus-host` or
`--civicclerk-tenant`, `--jurisdiction-id` keeps its older meaning (the government those portals belong to).

## The nightly command

`.claude/commands/nightly-crawl.md` step 1 still names the CivicClerk tenant
(`--civicclerk-tenant tuscaloosaal`, from #2266). Switching it to
`python -m scrapers.platforms.run --jurisdiction-id tuscaloosa_0177256 --apply`, so the step
names no URL, is a follow-up once #2266 merges.

## dbt

- `stg_jurisdiction_meeting_source_history` (view over the bronze table).
- `jurisdiction_meeting_source_history`: every row, current and closed. Primary key
  `meeting_source_id`; foreign key `jurisdiction_id` to `jurisdictions`.
- `jurisdiction_meeting_source`: one row per current source (`ended_at is null`), same keys.

Both marts are published to `public` through `publish_public_serving`, scoped to the launch states.
