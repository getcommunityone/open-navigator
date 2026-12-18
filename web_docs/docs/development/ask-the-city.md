---
title: Ask the city
description: How a reader asks a government for a number it hasn't published, how the reply reaches us, what we keep, and the conversions it counts (#4059).
sidebar_label: Ask the city
---

# Ask the city

Issue: [#4059](https://github.com/getcommunityone/open-navigator/issues/4059). The review queue is
[#4060](https://github.com/getcommunityone/open-navigator/issues/4060).

Some numbers only a government has, such as how many short-term rental licenses count toward its cap. We can't email
every city ourselves, and we don't contact governments automatically (AGENTS.md, "Contact"). So where a number is missing,
the site gives the reader the question, and the reader sends it.

## What the reader gets

On the short-term rentals topic, with a city or town in scope: on the rules map, and in "What you can do".

1. **Ask [city]** opens the question. Where we have read the city's law it names the city's own caps (`license_count`).
   Anywhere else it asks whether a license is needed, whether there is a limit, and how many are active (`license_rules`).
2. **Where it goes.** The office the city names for the topic (`place_topic_contact`), or else city hall
   (`jurisdiction_contact`). With an email, the reader's own email app opens with the draft. With only a phone, there is a
   script to read. With neither, the city's website and the question to copy. An address is never guessed.
3. **I got a reply** takes the reply, and a link if the city publishes it.

Once someone opens the question for a place, readers see that for 14 days, so a city isn't sent the same question again
and again. We can see that the email app was opened, not that the email was sent.

When a city and a township share a name, the question goes to the city. Two cities, or two towns, of one name in a state get
no button: we can't tell which to ask.

## What we keep

Both are runtime tables in the API's own database, like `contact_submission`. The serving sync never copies them, shared
backups leave them out, and `public_reader` can't read them.

| Table | One row per | Holds |
| --- | --- | --- |
| `city_question_ask` | place, topic and question | the date last asked and a count |
| `city_question_reply` | reply sent in | the reply, its link and date, and `status` |

Neither has a field for who asked or who replied. Email addresses and phone numbers are taken out of a reply, and email
addresses out of its link, before it is stored. Names aren't detected, so a pasted name stays in the private text: the form
asks readers to leave them out, and the reply itself is never served. At most five replies wait for one place at a time.

**A reply is never shown until it is checked.** It starts as `pending`. The page says only that a reply is being checked.

## Checking replies

[#4060](https://github.com/getcommunityone/open-navigator/issues/4060). A local admin MCP server, so Claude does the
reading and the owner sees only the doubtful ones:

```bash
claude mcp add --scope user city-replies -- "$PWD/.venv/bin/python" -m navigator_mcp.city_reply_admin
.venv/bin/python -m navigator_mcp.city_reply_admin --check
```

Then ask Claude to "check the city replies". `city_reply_queue` lists them, `city_reply_record` records a verdict, and
`city_reply_report` counts asks, replies and confirmed figures by place.

**What may be confirmed without the owner is decided in code** (`ingestion.city_questions.review`), not by the prompt:

- The reply's link must be on a government site we hold for the place: its website when that is a `.gov` or `.us` address
  (`jurisdictions.website_url`), or the site of an office page we read ourselves (`place_topic_contact.source_url`). A
  website on a shared host, such as a Facebook page, never counts. Any other link is never opened.
- The tool reads that page, once, as `open-navigator`. Every figure must stand on it as its own number, close to words
  about short-term rentals and words saying it counts ones in use ("active", "issued").
- A figure equal to a cap goes to the owner, because the page may be showing the limit. So does a figure that differs
  from one we already hold for that area and date.
- If any check fails, the reply goes to the owner with the reason. So does a page that refuses us, a PDF, or a reply with
  no link.

**The owner's answer** is recorded with `city_reply_owner_decision`, which keeps the owner's own words and works only on a
reply already sent to them. The code can't prove who is typing in the chat. That rests on the assistant following its
instructions, so keep the permission prompt on for that tool. A wrong entry also can't reach the live site until the
table is built and published.

A confirmed figure lands in `bronze.bronze_place_license_count`. `stg_place_license_count` reads it together with the seed
`place_license_count`, so building `place_law_area` puts it on the map. A reply about a place whose law we haven't read
has no map area to show in yet. Its figure is kept, and reading that city's law is #3102.

The replies are in the site's database. To check the live site's replies from this machine, set `CITY_REPLY_DATABASE_URL`
to that database; without it the tool reads the local one.

## Conversions

| Action | Fires | Parameters |
| --- | --- | --- |
| `ask_city` | when the reader opens the question in email, calls, or copies it | `topic`, `state_code`, `method` (`email`, `call`, `copy`) |
| `city_reply_sent` | when the API confirms it stored a reply | `topic`, `state_code` |

Both are action codes: Google Analytics receives them as `take_action`, with the code in `content_type`
([Analytics events](./analytics-events.md), #4121). The same steps go to `/api/conversion-events` as action `ask_city`, with
the steps `opened`, `mailto_opened`, `number_opened`, `copied` and `reply_sent`.

## Coverage

Local warehouse, 16 December 2026: `jurisdiction_contact` holds 3,267 places, 798 with an email and 3,262 with a phone.
22,913 cities and towns have a website on record. To add a city's own office for a topic, copy it from the city's page into
the seed `topic_office_contact`, with the page and the date, and build `place_topic_contact`.
