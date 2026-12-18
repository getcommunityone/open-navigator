---
pr: 4602
branch: fix/4588-trust-action-release-review
title: "fix(trust): plain take-action paths, contact before sign-in, a working API example, hide a name without sign-in, keep meeting places (#4588)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: e42ed3f43a7c80bf37093c2661750d05c632a2ec
verdict: approve-with-nits
---

# PR Review: trust and take-action fixes from release review v1.0.0-rc.1

## Summary

The PR fixes the trust and take-action items from release review v1.0.0-rc.1 (#4588): plainer take-action paths, the
contact email before sign-in, a working API example, hiding a name without signing in, and keeping public meeting places
in redacted text. An independent review found two blocking problems. Both are now fixed in commit 88c5667:

1. **Home addresses leaked through the redactor (privacy, fixed).** In `packages/core-lib/src/core_lib/privacy/names.py`:
   - When capitalised words that name no place come right before "at", "on" or a bare address ("Jane Doe at 12 Oak
     Avenue", "Mike Smith 45 Elm Street"), they mark a speaker, and the address is removed even when the sentence names
     a public place.
   - Meeting-place nouns now sit in their own pattern, `_MEETING_PLACE_WORDS`. They count only in the place name just
     before the address, never anywhere in the sentence. So the sentence-level check is the same as on main.
   - "annex" on its own no longer counts. It must be "annex building", or "county", "city", "courthouse" or "government
     annex", so the surname in "John Annex, 45 Elm Street" no longer keeps an address.
   - The redactor stops reading at the end of the address's sentence only for a known public place (a notice, or a
     named place just before the address). For any other address, home words in the next sentence still remove it.
   - All five leaking sentences from the review, and the "John Annex" case, are now in
     `test_speaker_address_is_removed_even_beside_a_public_place`.
   - I re-ran the reviewer's side-by-side script on 22 sentences. The only difference from main is the intended one:
     "The meeting will be held at 45 Elm Street." keeps the address.
2. **The e2e selectors broke when the button was renamed (fixed).** Journeys 01 and 14 in `web_app/e2e/journeys.e2e.ts`
   now click `getByTestId('find-my-town').getByRole('button', { name: 'Find your town' })`. The selector is limited to
   the lookup form because the header's place toggle also has the label "Find your town", and a page-wide match would
   be ambiguous. `site-map.md` and `conversion-coverage.md` now say "Find your town".

I also fixed one nit: `IsThisYou.test.tsx` now mocks a signed-out reader and lists every sign-in provider, so the "email
before sign-in" order is actually checked. The assertion is no longer behind an `if`.

## Checks

- `tsc --noEmit -p .` (web_app): clean.
- vitest on 45 files (`IsThisYou.test.tsx`, `plainNames.test.ts`, `src/components/home`): 495 passed, 0 failed.
- pytest on `test_privacy_names.py`, `test_privacy_obituary.py`, `test_redact.py` and `tests/test_privacy_redaction_api.py`:
  145 passed.
- ruff on `names.py` and `test_privacy_names.py`: 28 findings, the same count as before this commit. None are new.
- The reviewer's side-by-side script `/tmp/claude-1000/s/916937137211/scratchpad/rv/cmp.py`: 1 difference from main
  (the meeting notice, intended).
- Not run: the e2e journeys (CI doesn't run them either). The required CI checks on 88c5667 still need to go green
  before merging.

## Rules

- **Neutrality and plain words (#4310, #4493):** nothing to flag. The new strings are plain and neutral, take no
  position, and add no give link.
- **No fabricated data:** every count comes from `/api/stats` or `/api/coverage`, with an empty state when it's
  missing.
- **Privacy:** the address leaks the review found are closed and covered by tests. Redaction now removes at least as
  much as main, except that a meeting notice keeps its public place (on purpose).
- **Pre-existing privacy gap (main too, not caused by this PR):** a surname that is also a place word still keeps a
  home address: "Mike Church of 45 Elm Street" and "Robert Plant, 45 Elm Street". This needs its own `action-item`
  issue.
- **Docs:** `privacy-and-data-ethics.md` now says the address is removed after a speaker's name "of / from / at / on, or
  none". Its paragraph explains the place-name-only rule for meeting-place nouns and when the redactor stops at the end
  of a sentence. `site-map.md` and `conversion-coverage.md` use the new button name.

## Nits

- `Developers.tsx`: the "Counts as of" date comes from `/api/stats` but sits under the coverage line, whose figures
  carry no date. Move it directly under the nonprofit and meeting lines.
- The dbt twin of the redaction still follows the old rules, so text it serves can still show "(address removed)" for a
  meeting notice. If the two should match, track it as an `action-item` issue.
- `MeetingChat.tsx`: the `typeof window` guard on `back` is unrelated to this PR (harmless).
- CI: confirm Frontend Build, Documentation Build, Backend Tests, API Types and PR conventions are green on the head
  commit before merging.

## Owner decisions added (2026-12-18, commit "fold Topics into Data stories and use support@communityone.com")
- Topics fold into Data stories: footer link removed, `/stories` links "All topics" for the same place; `/browse-topics` keeps its address. `footerLinks.test.ts` and `SiteFooter.test.tsx` assert the fold (vitest 5 passed, 0 failed; the wider set 29 passed before the one updated assertion).
- Public contact is support@communityone.com across the site, API, legal pages and docs; `auth.py` uses the shared `SUPPORT_EMAIL`. pytest on the auth, contact and donation tests: 115 passed. Ruff: no new findings (4 existed before in `error_pages.py`).
