---
pr: 4303
branch: feat/4295-site-alerts
title: "feat(alerts): see topic alerts on the website"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: alerts on the website

## Summary

A signed-in reader gets a bell, an `/alerts` page and one message a visit, from the same confirmed agenda items the emails
use, and can keep topic alerts on the website only.

## What was checked

- **One rule for what alerts.** `site_alerts` calls `topic_alerts.match`, `load_details` and `alert_item`; only the choice of
  reader differs. A guessed or past item never shows, and an item the mart stops confirming leaves the list.
- **Privacy.** Both routes need sign-in, read only the signed-in reader's rows, are `no-store` and are on the never-cache
  list. The browser's copy is keyed by reader. Logs and spans hold counts; an error logs its class only. No passage of
  matched text is sent.
- **Email.** A reader who chose `site` gets no topic alert from the weekly or daily job, and still gets a followed place's
  weekly email. Seeing alerts on the site never causes an email to a reader who stopped them or isn't verified.
- **Migration 132** runs twice, keeps the CHECK and the constraint's name, and matches `api/models.py`. No page or job reads
  the `AlertMatch` model, so an API deployed before the migration loses only this feature (503, no bell).
- **Real Postgres.** The database tests ran on a throwaway cluster on this machine, not only in CI.
- **Accessibility.** The bell's name says how many are new; the message is in a status region that exists before it fills; it
  waits while hovered or focused; its targets are 44 px; each source link names its meeting.
- **Browser:** 320, 390 and 1,280 px with test answers. Found and fixed there: the message's close button fell onto its own
  line. Nothing scrolls sideways and the message sits above the phone's bar.
- **No invented data.** The count and every line come from the server; nothing shows until it answers.

## Findings

### Blocking

None.

### Nits

- `GET /api/me/alerts` writes (it records new matches). It writes each match once, and only for the reader asking.
- Opening the page marks every alert read, including any past the first 100 it lists.
- Not checked with a real signed-in account: that needs migration 132 on the database the site uses.
- The message covers the bottom corner of the home map for up to ten seconds, once a visit. The owner asked for a toast.
