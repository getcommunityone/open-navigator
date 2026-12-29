---
pr: 5533
branch: feat/5524-my-towns
title: "feat(place): My Town and My Towns, with a row to move between them (#5524)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 2aa6f5d76f66ac3995b4056b2a522cc6e1a7a296
verdict: approve-with-nits
---

# PR Review: feat(place): My Town and My Towns, with a row to move between them (#5524)

## Summary

The menu says My Town, or My Towns with two or more. A row over each town page moves between them, and "Make this my town"
sets another town. An independent review of the first version asked for changes. Each one is fixed and has a test.

## What the first review found, and what changed

| Found | Now |
|---|---|
| A third of school district ids look like a town's, so districts were counted as towns | `GET /api/follows` gives `place_type`; only a city, town or county counts |
| Two towns with one name in a state were merged, doubled or opened wrongly | Told apart by record id; the account's id is remembered in the browser that picked it |
| The row vanished for a moment on a switch, while a lookup ran | The list makes no request of its own |
| Two quick presses could leave the first town active | The last press wins; a late county answer is dropped when another town is active |
| Switching away and back, or "Make this my town", wiped the account's school board | The account's town comes back as the account has it, and isn't saved again |
| Names such as "Nashville (Metro …)" couldn't be found again | Saved and shown by the plain name |
| The "is now your town" line could show for a town no longer active | Shown only while that town is active |
| The docs said nothing more is asked of the server with one town | Corrected: a signed-in visit reads the follows once |

## 🔴 Blocking

None.

## 🟡 Should fix

None.

## 🟢 Nits

- The account holds a town's name only. On a second computer, a town that shares its name with another in the same state
  opens by name, which may be the other one. Documented in the guide.
- With no id known for the account's town, its link opens the town's first tab, not the same tab.

## Checks run

- Related vitest files: 197 passed, 0 failed; after the picker tests were added, `place/myTowns` and the guard tests: 41
  passed, 0 failed.
- `pytest tests/test_follows_routes.py`: 22 passed. `tests/db/test_follows_db.py` was updated and not run here (it needs a
  test database).
- `_place_types` read against the local warehouse: `city` for Tuscaloosa, `school_district` for Federal Way's district.
- Scoped `tsc` and eslint: no errors. `api.types.ts` regenerated.
- Local browser, stand-in account, 320, 390 and 1440 px: no sideways scroll, 44 px towns, Tab and Enter, Back, a press with
  Ctrl opens a tab and changes nothing, the menu and Reels agree in five cases. axe: nothing on the town page; the
  picker page shows only `label-content-name-mismatch` on `.sh-profile`, which was there before and is fixed in #5532.

## Rules

- Privacy: the browser remembers the record id of the account's town, the same id its saved place already holds. Nothing new
  goes to the account, and no email is turned on.
- Neutrality, content safety and data: no new feed or claim.
