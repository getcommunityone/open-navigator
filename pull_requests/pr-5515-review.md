---
pr: 5515
branch: feat/5514-pick-town-after-sign-in
title: "feat(web_app): a person picks their town right after sign-in, and the account keeps it (#5514)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: claude-fable-5-2 (author's session) with an independent Sonnet read of the diff
verdict: approve-with-nits
---

# PR Review: a person picks their town right after sign-in, and the account keeps it (#5514)

## Summary

Right after a sign-in, an account with no town is asked for one in the header's town picker: "Pick your town", or
"Keep Tuscaloosa, AL?" when the browser already has a town. Nothing is sent to the account until the person answers.
The account keeps the state, county, city and school board of the town, never a ZIP, an address or coordinates.

An independent reviewer read the first commit and found no blocking defect and six things to fix. Five are fixed in
this PR and one is recorded as a limit of the test setup. The list is under "Independent review".

## Scope of change

- `web_app/src/contexts/accountTown.ts` (new) and its tests: the rules, as plain functions.
- `web_app/src/contexts/LocationContext.tsx`, `web_app/src/hooks/usePlacePick.ts`: a pick keeps the town with the
  account only when its caller asks, and answers whether the account kept it.
- `web_app/src/components/SiteHeader.tsx`, `LocationPickerDialog.tsx`, `AddressLookup.tsx`: the welcome, Keep, Not
  now, the line shown when the account didn't keep the town, where the keyboard starts.
- `web_app/src/contexts/AuthContext.tsx`, `web_app/src/lib/authRefresh.ts` (new): a re-read of the account after a
  change signs nobody out for a server problem.
- `web_docs/docs/guides/site-navigation.md`, `web_docs/docs/legal/privacy-policy.md`.

## Rules checked

- **Privacy ("collect only what a feature needs, and say why").** The request body is `state`, `county`, `city`,
  `school_board`, `profile_completed`; a test sends a place with an address, coordinates and a record id and checks
  none of them leave. The picker says why it asks and what is kept; the privacy policy says the same.
- **Nothing silent.** A town from before the sign-in is offered ("Keep …?"), not saved by itself. A signed-out
  visitor sends nothing (0 requests in the browser check).
- **No email by surprise.** Both welcome lines end "This turns on no email."; no follow is made.
- **44-pixel targets, phone fit.** Keep 295×44, Not now 82×44; at 320×568 the dialog is 16 to 552 and scrolls inside
  itself (content 806), no sideways scroll.
- **Neutral, plain words; no text forced into capitals; no made-up data.** Nothing new shows a number.
- **Docs with the change.** Both pages updated in this PR.

## Independent review

| # | Finding | What was done |
|---|---|---|
| 1 | A lookup anywhere (the Home town box) overwrote the account's town, with no note saying so. | Fixed. Only a town looked up in the header's picker, or any pick that answers the welcome, goes to the account (`keepsWithAccount`). The Home box changes the browser only. |
| 2 | Opening a saved place wiped the account's county and school board. | Fixed by the same rule: a saved place opened from the plain picker is a visit, and sends nothing (browser check: 0 requests, account still Auburn with its school board). |
| 3 | Existing accounts with no town are asked too, not only new ones. | Kept on purpose, and now said in the guide and in a dated note on the issue. |
| 4 | A failed save closed the picker without a word. | Fixed. The picker waits for the account; on a failure it stays open with "We could not keep your town with your account. It is set on this browser. Please try again.", and the next visit asks again (`afterPick`, `forgetTownAsked`). |
| 5 | Every pick could sign the person out: the re-read after a save cleared the token on any error. | Fixed for the re-read (`failedReadSignsOut`): only a 401 or 403 signs out. The first read of a visit is unchanged; that is its own issue (see Follow-ups). |
| 6 | The wiring tests only match source text. | Partly. The two decisions moved into plain functions with real tests (which picks reach the account; what happens after a save, with a stand-in browser store and refused and offline requests). A rendered test with effects can't run here: vitest runs in node with no DOM. The wiring was exercised in a browser instead (below). |

Reviewer's nits, all applied: the keyboard starts on Keep or the ZIP box in the welcome, never on Close; the privacy
policy says "exact location"; the guide names what does and doesn't change the account; the save uses this tab's own
token.

## Checks run

- `npx vitest run` on the changed files, their callers' tests and the seven guard tests: **177 passed, 0 failed**
  (46 of them new: 42 in `accountTown.test.ts`, 4 in `authRefresh.test.ts`).
- Scoped `tsc` over the changed files and their callers: exit 0. `eslint` on the changed files: 0 errors.
- Browser, local copy on port 5195, a stand-in signed-in account (account routes answered by the test browser, no real
  sign-in), 390×844 unless said:
  - No town anywhere: "Pick your town", keyboard on the ZIP box; Not now closes it, 0 requests; not asked again.
  - Browser has Tuscaloosa: "Keep Tuscaloosa, AL?", keyboard on Keep, 0 requests before the answer.
  - Keep while the account refuses (500): picker stays open with the line, and the asked mark is cleared. Keep again
    once it accepts: one more request, picker closes, a reload doesn't ask.
  - Refused, then closed: the next visit asks again.
  - Keep accepted but the re-read of the account answers 502: still signed in.
  - Account has Auburn, a saved place (Tuscaloosa) opened from the picker: header shows Tuscaloosa, 0 requests, account
    unchanged.
  - Account has Auburn, ZIP 36830 looked up in the picker: one request with the full town, picker closes.
  - Signed out: no picker, 0 requests.
  - 320×568 and 1440×900: fits, scrolls inside, no sideways scroll.

Pictures: `pull_requests/assets/5515/`.

## Not checked

- A real OAuth sign-in end to end, a real phone, Safari, Firefox, a screen reader.
- The Home town box while signed in was not clicked in the browser; a test pins that it asks nothing of the account.

## Blocking

None.

## Follow-ups (issues)

- The first read of the account on a visit still signs the person out on any error, a dropped connection included.
  That was so before this PR. Logged as its own issue, linked from the PR.

## Nits

- Settings' own ZIP box still says "Nothing stored." to a signed-in person; Settings saves the town with its own Save
  button, so the line is true until Save is pressed, but it could say so.
- The account keeps the town's name, not its record id, so two same-named towns in one state can't be told apart
  there. The browser's saved place has the same limit.
- The asked mark is per browser, not per account: a second person signing in on the same browser isn't asked. That is
  the quiet choice; the header's "Choose your town" is still there.
- After a failed save the asked mark is cleared, so the welcome can open again on the next change of town in the same
  visit, not only on the next visit.
- "Topics you follow" at sign-in, which the prototypes show, is not part of this.
