# PR #2455 review: sites on county shapes

verdict: approve-with-nits

Closes #2454. Rubric: `.claude/review-rubric.md`.

- It removes the early returns to the street map, and the existing `SiteMarks` SVG path is reused. Real site rows only.
- One layer at a time (AGENTS.md). The key and credit are kept.
- **Nit:** `SiteLayerFrame`/`SiteStreetMap` may now be unused by these maps. A follow-up can delete them if nothing else imports them. Pin popups (`?site=`) aren't on the SVG marks.
