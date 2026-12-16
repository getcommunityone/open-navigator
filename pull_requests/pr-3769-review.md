# PR #3769 review: docs(captions): keep the unused public_* fields on caption-facts

verdict: approve

## Summary
A one-sentence docs change. It records that the three unused caption-facts fields are kept, which closes #2162's last open item.

## Checked against .claude/review-rubric.md
- **Issue and branch:** `docs/2162-...` with Closes #2162. The issue's test item merged in #3732, so this is its last item.
- **Decision written down:** the choice and its reason are on the governed page `story-captions.md`.
- **Correctness:** `public_for_meetings` and its siblings appear in `web_app/src/api/topics.ts`, `readingKey.ts` and the generated `api.types.ts` for other endpoints, so keeping them is the no-risk option.
- **Served paths, privacy, data:** none touched.

## 🔴 Blocking
None.

## Nits
None.
