---
pr: 5362
issue: 5343
verdict: approve-with-nits
---

# PR #5362 review

Reviewed against `.claude/review-rubric.md`, range `origin/main...HEAD`. One commit, `9d65e75f8 fix(web_app): show analysed meetings with decisions on Home national strip (#5343)`. It touches three files in `web_app/` and nothing in `api/`.

I could not read CI or the PR body: `gh` is not installed here and the GitHub MCP server failed to connect. The "Checks" item below says what is unverified. I did not run `tsc` or vitest, because the repo rules forbid whole-suite runs and I only read the diff.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. No numbers or fallback constants were added. The empty state is plain text.
- **Personal data, privacy, data changes:** none.
- **Nonprofit and neutral:** the one new string is "No meetings with analysed decisions are on file yet." It is plain and neutral. It takes no side and has no loaded words. The change does not touch legislation, candidates, places of worship or giving, so the neutral line is not needed.

## What I checked

### 1. `sort=interesting` in `api/routes/meeting_browse.py`

- `_ORDER_BY["interesting"]` (lines 213-218) is `mb.top_interestingness_score DESC NULLS LAST, <parsed meeting_date> DESC NULLS LAST`. The list query adds `mb.event_meeting_id DESC` as a final tiebreak (line 1005), so paging is stable.
- `include_unanalyzed` (lines ~946-950) is true only when `sort_key == "recent"`. With `interesting`, the union leg is skipped and the query reads `meeting_browse` alone, which holds only analysed meetings. This is what the fix relies on, and it works: unread recordings cannot appear on the national strip.
- **Gap in the API, not this PR:** the "dates later than today are bad data (#472)" guard (lines ~985-990) runs only for `sort_key == "recent"`. A meeting with a bad future date and a high score could now lead the national strip, because `interesting` skips that guard. See Nit 1.
- **Unscored meetings:** `NULLS LAST` keeps meetings with no scored decision at the end, and they still fill the six slots. The strip is "analysed meetings, best scored first", not "meetings with decisions". Nit 2 covers the empty-state wording, which does not match this exactly.

### 2. Local scopes are untouched

- `recentMeetingsParams` returns `sort: national ? 'interesting' : 'recent'`. State, city and jurisdiction scopes still send `recent`.
- With `national` false, `state`, `city` and `jurisdictionId` resolve exactly as in the old inline code. With `jurisdictionId` set, state and city stay `undefined`. `limit` stays 6.
- The `queryKey` is unchanged and already contains `national`, so the cache does not mix the two.
- Only `HomeV9.tsx:339` (local, `national={false}`) and `HomeV9.tsx:352` (national) render this strip. The Town front-page sections do not use the national flag.
- In `MeetingHighlights.tsx`, the empty-state change is gated on `national`. Local scopes keep "No recorded meetings for {placeLabel} yet."

### 3. Empty state: accurate and neutral

- It is neutral. It is accurate for the national case and does not claim a count.
- The error branch comes first, so a failed load never reads as "none on file". Good.
- Wording: the app uses "analyzed" elsewhere (`The latest meetings, analyzed or not yet`), and this string uses "analysed". Nit 3.

### 4. Tests guard the fix

- `recentMeetingsParams` is tested for national (`sort: 'interesting'`, all place fields `undefined`, `limit: 6`), state plus city, and jurisdiction. These would fail if the sort were reverted or leaked into local scopes. This is the real guard.
- The empty-state test reads `MeetingHighlights.tsx` as source text and checks that the string is present. It would still pass if the string moved to a dead branch or the `national` condition changed. It does not render the component. See Nit 4.
- The `(highlights as Record<string, unknown>).recentMeetingsParams` casts are loose, so a rename fails at runtime instead of at the type check. This is cosmetic.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None that block merge.

### 🔵 Nits

1. **Future-dated meetings are not guarded under `interesting`.** In `api/routes/meeting_browse.py`, the `<= current_date` filter (#472) applies only to `sort=recent`. A mis-dated analysed meeting with a high score could now head the Home national strip. Move the guard so it covers every sort, or add a test that national cards are never dated after today. This is an API change and outside this PR's scope. If it is real work, it needs its own `action-item` issue under a story. The home strip is exposed to it now.
2. **Tab label no longer matches the content.** The national tab still reads "Latest meetings" (`MeetingHighlightsTabs`, `id: 'latest'`) and the skeleton says "the latest meetings". The cards are now ordered by interestingness, not date. Under "scope label must match the active filter" (`web_app/CLAUDE.md`), the national tab should say what it shows. For example: "Meetings with analysed decisions". The empty state already describes the new content, but the label above it does not. Also, the empty text says "analysed decisions", while unscored analysed meetings can still appear.
3. **Spelling.** "analysed" in the new string and the commit message versus "analyzed" in the existing UI copy and API docs. Pick one.
4. **Empty-state test is a source-text check.** Prefer rendering `MeetingHighlightsTabs` with `national` and empty data and asserting the text. A string match on the file does not prove the branch is reached.
5. **Docs.** The change alters what the Home national strip shows. I found no governed page named in the PR. If one lists the national strip's sort, update it. I could not check the PR body for this.

## Compliance table

| Rule | Result |
|---|---|
| Issue first | Branch `fix/5343-home-national-meetings-analyzed` follows `<type>/<issue>-<slug>`. I could not read the PR body for `Closes #5343`, and I did not read issue #5343's four parts. |
| Conventional Commits | Yes: `fix(web_app): …(#5343)`. |
| No fabricated data | Pass. |
| Scope label matches filter | Partly. The empty state matches, the tab label does not (Nit 2). |
| Match evidence on filtered tiles | Not affected. |
| Trends are shares | Not affected. No trend claim is added. |
| Never run a whole suite | The new test file is small and targeted. |
| Telemetry and logging | Not applicable. There are no API or script changes. |

## Checks

- **CI on `HEAD_SHA`:** not read. `gh` is unavailable here, so Frontend Build, Documentation Build, Backend Tests, API Types and PR conventions are unverified. Check them before merging.
- **Local:** I ran no tests. Before merge, someone needs to run `cd web_app && npx tsc --noEmit` and `npx vitest run src/hooks/useMeetingHighlights.test.ts`.

## Verdict

`approve-with-nits`. The fix is correct and narrow. `interesting` skips the unanalysed union, so the national strip holds analysed meetings only. Local scopes are provably unchanged, the empty state is neutral, and the param tests guard the sort. Merge once CI is green. Nits 1 and 2 are worth a quick follow-up. They are not blocking.
