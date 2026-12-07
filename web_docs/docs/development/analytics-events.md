---
title: Analytics events and conversions
sidebar_label: Analytics events
description: The Google Analytics 4 events the site sends, their parameters, which are conversions, and what is never sent.
---

# Analytics events and conversions (#2323)

The site reports what readers do to Google Analytics 4 (property `G-5EQV815915`), so the actions on the site can be
measured as conversions. Every event goes through `track()` in `web_app/src/lib/analytics.ts`.

## When GA loads

`web_app/index.html` loads GA only when all of these hold:

- the site is on a real host, not `localhost`, `127.0.0.1` or `*.local`, so local runs and tests never send hits;
- the browser hasn't sent Do Not Track or Global Privacy Control (`navigator.globalPrivacyControl`).

Google Signals and ad personalisation are off. To check events, add `?ga_debug=1` to any page, on any host, and watch
**Admin → DebugView** in GA.

## What is never sent

`track()` accepts only the event names and parameter keys below. Each value is a short code: a topic slug, a two-letter
state, or an action name. Values with spaces, `@`, `+` or seven or more digits are dropped, so no message text, phone
number, email or address can go out by mistake (AGENTS.md, "Our users' data"). No URL on the site carries an address,
phone number or email.

## Events

| Event | When | Parameters | Key event (conversion) |
| --- | --- | --- | --- |
| `take_action` | The reader follows a way to act: a meeting's own page, a government's meetings, a nonprofit. #2305 adds calling or emailing an official, sending to someone, and booking a health visit. | `action`, `topic`, `state_code`, `for_someone_else` | **Yes** |
| `share` | The story was shared through the device's share sheet, or its link was copied. | `method` (`native`, `copy`), `content_type` | **Yes** |
| `pwa_install` | The reader added the site to their phone. | none | **Yes** |
| `select_content` | The reader started a story (`content_type=story_start`, `item_id`=topic) or opened a state's story from the map (`story_from_map`, `item_id`=state). | `content_type`, `item_id` | No |
| `map_drill` | The map drilled into a state, or back out to the country. | `level`, `state_code` | No |

Page views come from GA's enhanced measurement ("Page changes based on browser history events"). It must stay on in
**Admin → Data streams → Web → Enhanced measurement**, because the app changes pages without reloading.

## Marking key events in GA (owner)

In GA, go to **Admin → Events** and mark `take_action`, `share` and `pwa_install` as key events. They appear in that list
after their first hit from the live site. To report on them by action, register `action`, `topic`, `state_code`,
`method` and `for_someone_else` under **Admin → Custom definitions → Custom dimensions** (scope: Event).

## Adding an event

1. Add the name to `AnalyticsEvent`, and any new parameter key to `AnalyticsParams` and `KEYS`, in `analytics.ts`.
2. Call `track()` where the reader acts, after the action succeeds (for example after the share sheet resolves).
3. Add a row to the table above, and say whether it is a key event.
