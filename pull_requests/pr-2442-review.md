# PR #2442 review: draw inherited county colour pale

verdict: approve

Closes #2441. Rubric: `.claude/review-rubric.md`.

- **Correctness:** opacity applies only when `fill.own` is false. Counties with their own reading and counties with no fill keep opacity 1. A unit test covers both cases.
- **No fabricated data:** no new values. The colours and counts are unchanged; only the strength changes.
- **UX rules:** the note names solid and pale, and the key is unchanged. Simple first: one layer, no new controls.
- **Docs:** a dated line in `data-stories.md`, and a duplicate removed.
- **Privacy:** n/a.

Nits: none blocking.
