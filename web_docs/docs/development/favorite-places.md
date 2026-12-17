---
title: Favorite places
description: How a signed-in reader saves up to 10 favorite cities and switches to one in a click from the header's place picker.
sidebar_label: Favorite places
---

# Favorite places

A signed-in reader can save up to 10 places (#2895), for example their own city, the city where they work and a
parent's town, and then switch between them in one click instead of searching for each one.

## What the reader sees

- **Save:** a star button labelled "Save" sits beside Follow on every page of the place ([Your town pages](./your-town-pages.md)). It's also
  in the header's place picker, for the place the header shows. Once the place is saved the button says "Saved". On
  hover or focus it says "Remove", and a click removes the place.
- **Switch:** the header's place picker lists "Your saved places" first, above the address search. Choosing one rescopes
  the page the same way picking that town in the search does: the scope label, the map and the cards change together
  (`web_app/CLAUDE.md`).
- **The limit:** 10 places. Saving an 11th is refused with "You can save up to 10 places.", and nothing already saved
  is dropped to make room. Saving a place that's already saved does nothing.
- **Signed out:** the Save button opens the sign-in prompt, and signing in returns to the page. Nothing is kept in the
  browser in place of a saved list.

## API

All routes need sign-in (401 without it). They answer with `Cache-Control: no-store` and aren't on the response cache
allowlist (`tests/test_response_cache_allowlist_3540.py`).

| Route | Answer |
|---|---|
| `GET /api/me/places` | `{ places: [{ jurisdiction_id, name, state_code, state, created_at }], limit: 10 }`, oldest first |
| `POST /api/me/places` with `{ jurisdiction_id }` | 201 and the place; 200 if already saved; 404 for an unknown place; 422 `"You can save up to 10 places."` past the limit |
| `POST /api/me/places` with `{ state_code, city }` | The same answers. This is the header's place: the header keeps a state and a city name, not an id. It resolves to a city first, then a town, then a county, and the most populous on a tie |
| `DELETE /api/me/places/{jurisdiction_id}` | 204, or 404 if it isn't saved |

Code: `api/routes/favorite_places.py`, `web_app/src/lib/favoritePlaces.ts`,
`web_app/src/components/SaveFavoritePlaceButton.tsx`. Tests: `tests/test_favorite_places_routes.py`,
`web_app/src/components/SaveFavoritePlaceButton.test.tsx`.

## Storage and privacy

- A favorite is a `user_locations` row with `shared_level = 'city'` and a `jurisdiction_id`, so the feed
  (`/api/feed/config`, `/feed-setup`) follows the same places. Each place has one row per user, so saving a place the
  reader already follows at another level (a county) turns that row into the favorite. The limit,
  `MAX_FAVORITE_PLACES = 10`, is enforced in the API. It's checked before the insert, not under a lock, so two saves
  sent at the same moment at 9 places could both land. A double click on the same place answers 200 the second time.
- `name` is the jurisdiction's own name (`jurisdictions.name`, "Tuscaloosa"), the same form the header keeps for a
  city, so picking a saved place rescopes to it and the header's Save button knows the place is saved.
- The unique index `uq_user_locations_user_jurisdiction (user_id, jurisdiction_id)` is created with the table on a new
  database. On a database whose `user_locations` table already exists, the API's duplicate check does the same job. The
  owner can add the index there once no user has the same place twice. The feed's full-replace save drops a repeated
  place, so it never trips the index.
- Only the place is stored. Its name and state come from `public.jurisdictions`, never a street address or coordinates
  the reader typed (AGENTS.md, "Our users' data"). Logs and spans record counts only, never the user or the place.
- Deleting the account (the Facebook data deletion callback, `api/routes/data_deletion.py`) removes the reader's saved
  places and followed locations along with the account.
