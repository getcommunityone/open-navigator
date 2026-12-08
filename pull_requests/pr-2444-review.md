# PR #2444 review: map side column width

verdict: approve

Closes #2443. Rubric: `.claude/review-rubric.md`.

- **Scope:** CSS only, inside the `@container (min-width: 600px)` tall-layout block. The wide layout and phones are unchanged.
- **Risk:** at a 600 px container, the map shrinks to about 272 px. That is acceptable, and the column now reads.
- **No fabricated data:** n/a. **Docs:** a dated line is added.
