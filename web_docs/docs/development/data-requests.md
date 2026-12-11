---
sidebar_position: 67
title: Data requests to publishers
description: How we ask publishers for data we can't import without permission, track API access requests and technology grants, record sends, replies and renewals, and the admin page that tracks them.
---

# Data requests to publishers

[#2579](https://github.com/getcommunityone/open-navigator/issues/2579). Some sources hold data we can't import without
written permission (see [Data center source review](./data-center-source-review.md), "Ask first"). We ask the publisher.
Each ask is one GitHub issue, and the admin page at `/admin/data-requests` lists them with their status.

**The owner sends every request. Nothing is sent automatically** (AGENTS.md, "Contact").

## How a request is made

1. **One issue per request**, in the public repo, labelled `data-request` and `request: drafted`. The body starts with a
   two-column table: **Organization**, **Source** (a link), **Send to** (the address), **Contact seen at** (where we
   found the address), **Draft (Google Drive)** (a link) and **Related**. It then holds the full draft text and the
   address, so the request is readable without opening Drive.
2. **A copy in Drive**, in the folder
   [Open Navigator · Data requests](https://drive.google.com/drive/folders/1jyR4TxF3ru8nAVsI6D9IwvcXG5fiuVpJ).
3. **A Gmail draft** in the owner's Drafts, addressed and ready to send.
4. If no address exists for the publisher, label the issue `request: no contact` and say where we looked.

## API access requests and technology grants

The same list tracks two other kinds of ask ([#2869](https://github.com/getcommunityone/open-navigator/issues/2869)):

- **API access:** for example the YouTube API quota increase ([#2858](https://github.com/getcommunityone/open-navigator/issues/2858)).
- **Tech grants:** in-kind software, credits and discounts for the nonprofit, for example Google Workspace, Adobe Express,
  Jira, the Azure credit, QuickBooks through TechSoup and the Esri Nonprofit Program (#2859 to #2864). Their titles
  start `chore(tech-grant):`.

They use the same `data-request` and `request: *` labels. A granted program stays open until its renewal date is on the
owner's calendar.

## Optional table rows

The page reads these rows from the issue's leading table as well. Each is optional, and a missing or unreadable row
shows a dash; never guess a date.

| Row | What it holds | Example |
|---|---|---|
| **Type** | `Data request`, `API access` or `Tech grant`. Without it, a `(tech-grant)` title is a grant, otherwise a data request. | `Tech grant` |
| **Requested** | The date we asked, `YYYY-MM-DD` | `2026-11-23` |
| **Granted** | The date it was approved | `2026-10-20` |
| **Expected reply** | When an answer is due. A past date on a sent or replied request shows red, "overdue" | `2026-12-15` |
| **Renewal** | When a grant renews or expires. A past date on an open issue shows red, "overdue" | `2027-10-20` |
| **Value** | Seats, credit or discount, in words, as the program states it | `$2,000 a year` |
| **Related** | Issue numbers, linked from the page | `#2854, #2612` |

## Images in a request

A request or a follow-up can carry images, such as charts of a trial's results ([#3235](https://github.com/getcommunityone/open-navigator/issues/3235)).
An image must not show a private person's name (AGENTS.md, "Privacy and data ethics").

- **The files:** commit the PNGs to `web_docs/static/img/data-requests/<slug>/`, one folder per request, in the same
  pull request that files or updates it.
- **The issue:** embed each image in the draft text below the table, by its URL on `main`:
  `![What it shows](https://media.githubusercontent.com/media/getcommunityone/open-navigator/main/web_docs/static/img/data-requests/<slug>/<name>.png)`.
  PNGs are stored in Git LFS, so use `media.githubusercontent.com`: a `raw.githubusercontent.com` link serves the LFS
  pointer, not the picture. Push the image objects with `git lfs push origin <branch>` if the push is refused.
  The page reads only the leading table, and the first line of text after it ends the table, so start the draft
  with a heading or a sentence. The draft's own tables and images then never change a tracker field.
- **The Drive draft:** upload the draft as HTML with the images embedded as data URIs; Drive turns it into a Google Doc
  with the images in place. Check that the doc has the images before linking it.
- **The Gmail draft:** attach each PNG as an inline attachment and point an `<img>` at it with `src="cid:attN"`, where
  `N` is its position in the attachment list. Other image sources are removed. Before sending, read the draft back:
  the Gmail connector turns a bare domain such as `archive.org` into a `google.com/url` redirect, so write the name in
  words or as a full link.

## Labels, in order

`request: drafted` → `request: sent` → `request: replied` → `request: granted`, `request: declined` or `request: referred`.
`request: no contact` is used when no address exists, and `request: bounced` when the address failed. If an issue carries
several, the page shows the furthest along: granted, then declined, referred, replied, sent, bounced, no contact, drafted.

## Response categories

What the publisher's response was ([#2847](https://github.com/getcommunityone/open-navigator/issues/2847)). Each one is
a label, and the admin page shows it as the status.

| Label | Shown as | Use it when |
|---|---|---|
| `request: replied` | Replied | They wrote back and the conversation is still open (a question, "we'll look into it"). An automatic acknowledgement doesn't count. |
| `request: granted` | Granted | They agreed. Record the terms and the credit line. |
| `request: declined` | Declined | They said no. The source stays cited and linked only. |
| `request: referred` | Referred elsewhere | They didn't share their own data but pointed us to another source. Open a new request for that source and link the two issues. |
| `request: bounced` | Bounced | The address failed (for example "address not found") and no other channel got through. Find another contact, or move to `request: no contact`. If another address did get through, keep `request: sent` and record the bounce in a comment. |

## Recording a send or a reply

- **After the owner sends:** change the label to `request: sent` and add a comment with the date and the channel
  (email, contact form).
- **When the publisher replies:** change the label to `request: replied` and add a dated comment that summarises the
  reply. Then move to `request: granted`, `request: declined` or `request: referred`, with a comment on what was agreed,
  refused or where they pointed us.
- **When a send bounces:** add a dated comment with the failed address and the error. Use `request: bounced` only if no
  other channel got through.
- **Granted** triggers two things: the terms and the credit line go into
  [Citations](../data-sources/citations.md), and a loader issue is opened that links back to the request.
- **Declined** keeps the source as cited and linked only. Nothing is imported.

## The admin page

`/admin/data-requests` (admins only) reads `GET /api/data-requests`, which lists the issues labelled `data-request` from
GitHub and caches the result for 10 minutes, so a change to a label can take up to 10 minutes to show. It shows the type,
organization, program or source, address, status (with the granted date), the requested, expected-reply and renewal
dates, value, last update, and links to the issue, its Drive draft and related issues. Buttons filter by type
(`?kind=data`, `api` or `grant`). If GitHub can't be
reached the page says so and shows no rows.
