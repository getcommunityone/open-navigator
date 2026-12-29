---
title: Saved decisions
description: Save on a Reels clip, a Home card or a decision card keeps the decision on the reader's own device, with no account and nothing sent to us.
---

# Saved decisions

Issue [#5475](https://github.com/getcommunityone/open-navigator/issues/5475). The six-judge review of the three
prototypes (28 December 2026) asked for the vote, Save and Follow together above the video on each card. All three
prototypes had a Save with a list of saved decisions, and two said it needs no account.

## What the reader sees

- **Save** on a Reels clip, on a Home feed card that leads with a decision, and as the star on a decision card (the
  decision lists, `DecisionCardList`, and the card rows on a town's page, `LensCarousel`). It reads **Saved** once
  pressed; pressing it again takes the decision off the list. A card that doesn't open one of our decision pages (a
  meeting card) keeps its star for the visit only.
- **Saved decisions**, in the account menu (signed in or out) and as a section of Settings:
  `/settings?section=saved`. Each row opens our own page for the decision (`/decisions/:id`) and has a Remove button.
  The page says once: "Saved on this device. No account needed." An empty list says so in plain words.
- On Reels and on a Home card the outcome, its vote, Save and **Follow [town]** are in one row above the video or
  picture ([Reels](./reels-design.md)). A Home card shows Follow when its meeting's record names the town's id
  ([#5479](https://github.com/getcommunityone/open-navigator/issues/5479)): the button is the site's own Follow button,
  it reads **Following** for a town the reader already follows, and a signed-out press opens the sign-in prompt on its
  own line under the row, so no button moves. A town is never matched by its name, so a card whose record has no id has
  no Follow.
- **Following a town turns on its weekly email, and the card says so first.** Beside the button, before the click:
  "Turns on its weekly email" (`WEEKLY_EMAIL_SHORT`, the words Reels uses). After following, the card shows only
  **Following**; the switch that turns the email off is on the town's page and in Settings → Following
  ([Follows and subscriptions](./follows-and-subscriptions.md)).
- **The id is checked before it is served.** `GET /api/meetings` gives each card `jurisdiction_id` and
  `jurisdiction_place_name` (the name a follow of the place is listed under: its display name in
  `public.jurisdictions`, or its name; the button shows it, so it says what is followed). Both are null unless that
  table holds the place, its state is the card's state when the card has one, and its name is the name of the card's
  government, or of its city when the card names no government. Some records link a meeting to a same-named town in
  another state, and those get no Follow. If the check itself fails, the list is still served, with no ids.
- **What counts as the same name.** Letter case, accents, "St." for "Saint", a leading "City of", and a Census class
  word in lower case ("Bedford town", "Garden City city") don't matter. "County" and "Township" always do: a "Jackson
  County" meeting linked to the city of Jackson gets no Follow, and neither does a "South Burlington" meeting linked to
  Burlington. A capital "City" is part of the name, so "Kansas City" is never "Kansas".

- **Meetings can be saved too** (29 December 2026, [#5569](https://github.com/getcommunityone/open-navigator/issues/5569)).
  Save at the top of a decision's page and of a meeting's page puts it in this same list, so the cards, those pages and
  anything that counts the list agree. A saved meeting's `id` is its own path without the first slash
  (`meetings/82196`), and `savedPath(entry)` in `savedDecisions.ts` gives the page a row opens. Use it instead of
  building `/decisions/<id>` by hand.

- **Every press says what it did, with Undo** (29 December 2026,
  [#5593](https://github.com/getcommunityone/open-navigator/issues/5593)). Save shows "Saved on this device", a **View**
  link to the list and **Undo**. Taking a decision off the list, from its card or with Remove, shows "Removed from your
  saved list" and **Undo**, which puts the row back where it was with the date it was first saved. If the browser
  refuses to keep the list, the message says "Saved until you close this page". How the message works:
  [Follows and subscriptions](./follows-and-subscriptions.md#the-message-with-undo).

## The decision: on the device, not on our servers

- The list is kept in the browser's local storage under the key `saved-decisions`. Nothing about a saved decision is
  sent to the server, logged or counted in analytics, so it needs no account and no privacy notice beyond the line on
  the page (`AGENTS.md`, "Our users' data").
- It is a JSON list, newest first, of at most 200 entries. One more drops the oldest. Each entry holds only what the
  card showed, so the list draws without a request:

  | Field | What it is |
  |---|---|
  | `id` | the decision's `event_decision_id`, or a meeting's own path (`meetings/82196`) |
  | `headline` | the card's headline |
  | `place` | the card's place ("Testville, AL") |
  | `date` | the meeting's date as the card had it, or null |
  | `saved_at` | when it was saved, an ISO time |

- One file reads and writes it: `web_app/src/lib/savedDecisions.ts` (`listSaved()`, `isSaved(id)`,
  `toggleSaved(entry)`, `restoreSaved(entry, index)` for Undo, and the hook `useSavedDecisions()`), so Reels, the cards
  and the list never disagree. A second tab of the same browser sees a change at once.
- One function does a press, Remove in the list included: `pressSave(entry, onChange?)` in
  `web_app/src/components/SaveDecisionButton.tsx`. It saves first, then shows the message and tells the caller, so a press
  saves whether or not anything is listening. From 28 December 2026 until
  [#5502](https://github.com/getcommunityone/open-navigator/issues/5502), Save on a Home card saved nothing: the save
  sat inside a call to a listener the card doesn't pass, so it never ran. Reels passes one, and saved all along. A test
  now presses the Save of a real Home card.
- A browser that refuses storage still saves while the page is open; the list is gone on reload.
- Clearing the browser's site data clears the list. A reader on a second device starts with an empty list.

## Not built yet

- **Follow on a card from a followed topic or from the Disputed decisions and minutes lists.** Those cards come from
  `GET /api/topics/{id}/meetings` and `GET /api/lenses`, which don't serve the town's id yet. Only cards from the meeting
  list (`GET /api/meetings`, fields `jurisdiction_id` and `jurisdiction_place_name`) have Follow.
- **The same list on every device for a signed-in reader.** That needs a table and an API with their own contract; it
  is a later issue.
