---
pr: 2427
issue: 2426
verdict: approve
---

# Review of PR #2427

Reviewed against `.claude/review-rubric.md`.

- 🟢 Correctness: only POP navigations to entries first shown before the last pick are rewritten (replace). Refreshes and later entries are untouched. An entry never seen in this tab counts as new, so it is left alone (conservative). Verified in a browser (GA → Tuscaloosa → Back stays Tuscaloosa).
- 🟢 Privacy: `sessionStorage` holds only timestamps and history keys, no place or identity; the saved place already lives in `localStorage` (`user_location`).
- 🟡 Nit: a National toggle in the header isn't a pick, so Back can still undo it; that's by design here (it's a scope switch, not a search pick).
- 🟡 Nit: `usePlacePick` ↔ `useStickyPlace` import each other's constants (runtime-safe, used only inside functions).
- 🟢 Docs line present.
