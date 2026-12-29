---
pr: 5503
branch: fix/5502-save-on-home-card
title: "fix(web_app): Save on a Home decision card saves the decision (#5502)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2); the automated scan ran first. No second reader: the change is 13 lines of one component.
verdict: approve-with-nits
---

# PR Review: fix(web_app): Save on a Home decision card saves the decision (#5502)

## Summary
Pressing Save on a card in Home's feed did nothing. The button stayed "Save" and the decision never reached the
reader's list. It has been so on `main` since #5480 put Save on Home cards on 28 December 2026. Save on Reels worked.

The cause is one line: `onChange?.(toggleSaved(entry))`. When `onChange` is missing, JavaScript skips the whole call,
its argument included, so `toggleSaved` never ran. A Home card passes no `onChange`; Reels passes one. This PR moves the
press into `pressSave(entry, onChange?)`, which saves first and then tells the caller.

The author of this fix also wrote the bug (#5480), and found it only by doing the whole journey with a real click while
testing the header's new Saved link (#5500). The old tests pressed the button only with an `onChange`.

## Scope of Change
- `web_app/src/components/SaveDecisionButton.tsx`: new `pressSave`; the button calls it.
- `web_app/src/components/SaveDecisionButton.test.tsx`: three new tests and a helper that finds a component's props in
  a drawn tree.
- `web_docs/docs/development/saved-decisions.md`: names the function that does a press, and records the bug.

## CI Status
See the PR checks on the latest commit. Backend Tests skips: no Python changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. Every record in the tests is a marked test stand-in and stays in the test file.
- Personal data: none. A saved decision stays in the reader's own browser, as before; nothing is sent or logged.
- Neutrality: no wording changed.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
None.

### Checked, and fine
- **The new tests fail on the old line.** With `onChange?.(toggleSaved(entry))` put back and the tests kept:
  14 passed, 3 failed (the bare button with nobody listening, the Home card, and the source check). With the fix:
  17 passed.
- **The Home card test presses the card's own Save.** It draws `FeedPostCard`, takes the props the card gives its
  `SaveDecisionButton`, and presses that. A card that later passes different props is still covered.
- **No other save sits inside an optional call.** `grep -rn "?\.(toggle" web_app/src` finds nothing after the fix. The
  star on decision cards calls `toggleSaved` directly.
- **Reels is unchanged for the reader.** `onChange` still hears `true` or `false` after the save, in the same order.
  Seen locally: Save on a clip reads "Saved" and the line "Saved on this device" still shows.
- **Seen in a local browser with a real click, 390 px wide.** Home's first card: "Save" → "Saved", one decision stored.
  `/settings?section=saved` lists it, linked to `/decisions/:id`. A second press on the card: "Save", list empty.
  Pictures: `pull_requests/assets/5503/home-card-saved-phone.png`, `pull_requests/assets/5503/saved-list-phone.png`.
- **Our numbers always match.** No count is added or moved.

### Not checked
- A real phone, Safari, Firefox.
- The whole test suite and build: GitHub runs them.

## Nits
- A Home card says nothing more after the press than the button's own name changing to "Saved". Reels adds a line,
  "Saved on this device", with a link to the list. The header's Saved link (#5500) gives Home a way to the list; a line
  on the card could follow if readers miss it.
- The button's state is carried by its name ("Save: …" / "Saved: … Press to take it off your list."), not by
  `aria-pressed`. That was so before this PR and reads correctly; noted only.

## Verdict
approve-with-nits
