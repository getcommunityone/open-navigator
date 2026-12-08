---
sidebar_position: 67
title: Data requests to publishers
description: How we ask publishers for data we can't import without permission, where drafts live, how a send or reply is recorded, and the admin page that tracks them.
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

## Labels, in order

`request: drafted` → `request: sent` → `request: replied` → `request: granted` or `request: declined`.
`request: no contact` is used when no address exists. If an issue carries several, the page shows the furthest along:
granted, then declined, replied, sent, no contact, drafted.

## Recording a send or a reply

- **After the owner sends:** change the label to `request: sent` and add a comment with the date and the channel
  (email, contact form).
- **When the publisher replies:** change the label to `request: replied` and add a dated comment that summarises the
  reply. Then move to `request: granted` or `request: declined`, with a comment on what was agreed or refused.
- **Granted** triggers two things: the terms and the credit line go into
  [Citations](../data-sources/citations.md), and a loader issue is opened that links back to the request.
- **Declined** keeps the source as cited and linked only. Nothing is imported.

## The admin page

`/admin/data-requests` (admins only) reads `GET /api/data-requests`, which lists the issues labelled `data-request` from
GitHub and caches the result for 10 minutes, so a change to a label can take up to 10 minutes to show. It shows the
organization, source, address, status, last update, and links to the issue and its Drive draft. If GitHub can't be
reached the page says so and shows no rows.
