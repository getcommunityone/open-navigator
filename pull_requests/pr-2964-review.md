---
pr: 2964
issue: 2952
verdict: approve
---

# PR #2964 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2952-county-meetings-with-sides`, `Closes #2952`; the issue has all four parts.
- **Scans:** no secrets, no personal data, no data changes.
- **Fabricated data:** none. Every shaded county uses real meeting counts from `/places`, and a county with none stays plain.
- **Correctness:**
  - Home: `countyFill` takes the ramp only in `counties` mode, and only for sideless counties. The `meetings` (no sides anywhere), `state` and `loading` modes are unchanged.
  - `noSideMax` is computed over sideless counties, so the darkest blue is the busiest of them, and the key states that range.
  - Story: `colorFor` keeps for, against and the leans-against case, and only the former grey fallback becomes the ramp.
  - The key swaps "Unknown" only when the ramp row exists.
- **UX rules:** each county carries one thing. The new ramp avoids the stance hues, which is tested. The key names every colour drawn, from the same constant (ChartFrame rule).
- **Docs:** `map-colour-rule.md` has the rule and the owner's reason.
- **Verification:** unit tests pass, and Alabama in the browser goes from 3 coloured counties to 20 drawn.

No blocking findings.
