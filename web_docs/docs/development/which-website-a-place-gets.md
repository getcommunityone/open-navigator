---
title: Which website a place gets
sidebar_label: Which website a place gets
description: How we choose the one official website shown for a city, town, county or state when our sources name several (#5738).
---

# Which website a place gets

A government often has several web addresses, and its offices have their own. Our sources (the federal .gov list, county and
league directories, mayors' lists, Wikidata, Wikipedia and others) name up to 136 for one place. `public.jurisdictions.website_url`
holds one. The choice matters beyond the link itself: the search for agendas and minutes starts from it.

Until 2026-12-30 we took the first name alphabetically on the federal list. Nashville got its justice system's site, San
Antonio its emergency office, and Boston an old spelling. Now `int_jurisdiction_best_website` decides, in this order:

1. **An owner's correction** in the seed `jurisdiction_website_url_overrides`.
2. **A site that exists.** One whose last check found no such host goes last.
3. **A .gov site that at least two sources name.** Addresses that forward to the same site count as that site, and `http`,
   `https` and `www.` make no difference.
4. **A .gov that is just the place's own name**, unless its last check found nothing there, such as `laceywa.gov` for Lacey, Washington. The words must fit the kind
   of place: `xeniatownshipoh.gov` is not the city of Xenia's. Only a government can hold a .gov, while an old
   `ci.lacey.wa.us` or `.org` can lapse and be taken by anyone.
5. **Any other site that at least two sources name.**
6. **The better source**, then the site more sources name, then one that worked when last checked.

## Checking the addresses

`python -m ingestion.jurisdiction_urls.check` asks each address once, slowly, as `open-navigator`, and keeps the answer in
`bronze.bronze_jurisdiction_url_check`. It tries `www.` when the bare address has none.

| Option | Checks |
|---|---|
| `--several-sites --with-recordings` | places with more than one site on record and a recording this year, busiest first |
| `--no-address` | only addresses whose last check found no such host |
| `--resume 30` | skips what was checked in the last 30 days |

## When it is still wrong

A place whose own site none of the sources name, or that refuses our check, can still get an office's site or a neighbour's.
Miami, Oklahoma and Oregon were corrected by hand for this. Add a row to the seed with the place's id and its address, after
opening the address yourself.
