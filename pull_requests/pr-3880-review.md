---
pr: 3880
issue: 3094
verdict: approve
---

# PR #3880 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3094-news-place-topic`, `Refs #3094` (first slice); the issue has all four parts.
- **Scans:** no secrets, no fabricated data (counts come only from landed GDELT rows), no paid calls, no personal data served (gold only).
- **Data rules (CLAUDE.md):** transformations in dbt; explicit PKs and FKs as dbt constraints; `state_code` and `state` both carried; no dim/fact names; `news_count` is documented as a size, not a trend.
- **Correctness:**
  - `news_item_jurisdiction` is unique per (item, place) and the lateral `distinct` on topics keeps (place, topic, item) unique, matching the PK.
  - Blank topic ids are dropped; stories with no `story_at` fall outside the 12-month window (not null-counted).
  - Both models are new leaves (`dbt ls --select news_place_topic_item+`), so nothing downstream changes.
- **Verification:** `dbt parse` passes; ODCS check current. Not built against the warehouse here, so it is held (`hold: dbt rebuild`) for the owner's build.
- **Docs:** `news-podcast-linking-design.md` gains the section and the next steps.

No blocking findings. Held for the owner's dbt rebuild (repo rule for dbt changes), not merged by the agent.
