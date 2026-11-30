---
pr: 1568
branch: fix/1566-no-header-hamburger
title: "fix(web): drop the header hamburger; links on the right and place toggle on phones"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(web): drop the header hamburger; links on the right and place toggle on phones

## Summary
The owner asked for no hamburger at any width. This PR removes the ☰ menu. Data Stories and How It Works stay on the right at every width, and below 1024px the Local/National toggle (which used to be hidden) takes its own row. The header publishes its real height as `--site-header-h`, so the home page's in-page jumps land below the taller phone header. The read-only reviewer found no Critical issues. It found one Important regression: the story sound switch had lived only in the phone menu. That is fixed in `1a36188b`, which moves the switch into the account dropdown on story pages. Verdict: approve.

## Scope of Change
- Files changed: 8 (about +130 / -320)
- Areas touched: web_app, web_docs
- Commits:
  - `053f275b` fix(web): drop the header hamburger; links on the right and place toggle on phones
  - `665db5d5` docs(pr-1568): auto-write rubric review
  - `1a36188b` fix(web): story sound switch in the account dropdown; drop dead menu code
  - `37b6c260` fix(web): phones get one header row with State/National; links in the profile menu (owner follow-up)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | Read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data:** clean.
- **Destructive changes:** clean.

## Strengths
- Removes about 300 lines of phone-menu code: the panel, the focus trap, the scroll lock and their styles.
- The scope label and URL logic are unchanged (`HeaderPlaceScope`). Only the CSS placement moved, so the Scope Label rule holds.
- The scroll offsets now follow the header's measured height instead of fixed pixel values.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
- **Fixed:** story sound lost its phone control. Verified: the only other place to change it is Settings, which the signed-out dropdown doesn't link to. Fix: on stories, the account dropdown now has a `role="switch"` "Story sound" item, at every width, signed in or out. There's an e2e assertion for it at 360, 412 and 1440px.
- **Not a regression:** Docs and Data explorer for signed-out phone users. The phone menu on `main` didn't offer them to signed-out users either; it showed only Chat & Contact and the sign-in providers.

### 🔵 Nits / suggestions (Minor)
- **Fixed:** removed the dead `itemClass` path in `accountLinks`, and renamed `MENU_BREAKPOINT` to `PLACE_ROW_BREAKPOINT`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1566 has all four parts; branch and `Closes #1566` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | The toggle shows at every width; its logic is unchanged |
| Docs | ✅ | `guides/site-navigation.md` and three related pages; docs build passes |
| Tests | ✅ | e2e asserts no hamburger, the links and toggle on screen, and the sound switch |

## Test Coverage
- `npx tsc --noEmit` and `eslint` on the changed files: clean.
- `npm run build` and the `web_docs` build: pass.
- `node e2e/phone-place-header.check.mjs`: all pass, including a 320px phone.
- `node e2e/home-link.check.mjs`: every assertion this PR touches passes at 360, 412 and 1440px. One check fails at 360px, the selected-topic scroll. It fails the same way on unchanged `main`, so it's logged as #1567 and isn't from this PR.

## Follow-up commit `37b6c260` (owner request)
On phones below 640px the header is one row (mark · State/National · profile), and Data Stories, How It Works and Search moved into the profile menu. I checked:
- `tsc` and `eslint` are clean, and `npm run build` passes.
- `home-link.check.mjs` asserts at 360px and 412px that the links are absent from the header row, that the toggle sits beside the mark, and that the menu has all three links. At 1440px it asserts the menu has none of them. Only #1567 still fails.
- `phone-place-header.check.mjs` passes.

One bug came up while testing. The shared `menuBtn` style sets an inline `display: block`, which overrode the CSS that hides the phone links on wider screens. It's fixed with `display: undefined` on those links, and the 1440px assertion covers it.

## Verdict
approve
