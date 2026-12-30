---
title: Reading eBoard meeting pages
description: How we read a school district's public meeting pages on eBoard (Simbli), and when we stop.
---

# Reading eBoard meeting pages

Some school districts post their board meetings on eBoard, also called Simbli (`simbli.eboardsolutions.com`). We read the
public meeting list and the public agendas and minutes, and nothing else.

## What we do

- **Only public pages.** The meeting list, each meeting's page, and its published agenda and minutes. Never a page behind a
  sign-in, and never the policies, forms or directories.
- **As ourselves.** Every request names `open-navigator`, one at a time and slowly.
- **We stop at a bot check.** A "Verifying you are human" page, a CAPTCHA, a login, a 403 or a 429 means stop. We don't
  try to pass it with another browser, another address, saved cookies or a paid service.
- **Students are never named.** A child or student in a school board's papers is not named, quoted or tagged in what we
  serve.

When a district's page can't be read this way, we have no meetings from it. The way forward is to
ask the district for its agendas and minutes, or to use a copy it posts on its own site.

## Run it

```bash
python -m scrapers.platforms.run --eboard-site <site_id> --apply
```

`<site_id>` is the number after `S=` in the district's meeting list address. The reader is `scrapers.platforms.eboard`;
what it keeps is in [Meeting platform readers](../development/meeting-platform-readers.md).

The rules behind this page are in [Privacy and data ethics](../development/privacy-and-data-ethics.md).

## What was here before

Until December 2026 this page taught ways to get past eBoard's bot check, and the repository held a scraper made for it.
Our rules forbid both, so they were removed
([#5618](https://github.com/getcommunityone/open-navigator/issues/5618)).
