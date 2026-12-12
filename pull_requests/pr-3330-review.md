---
pr: 3330
branch: fix/3008-other-state-recordings
title: "fix(youtube): file other states' county channels under their real county, and test for it (#3008)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 4f95e9c70cdfcece4f69e57f0a44536cd3262f18
verdict: approve
---

# PR Review: fix(youtube): file other states' county channels under their real county, and test for it (#3008)

## Summary

Automated review (#648) for PR #3330 on `fix/3008-other-state-recordings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/seeds/youtube_channel_attribution_override.csv`
- `dbt_project/tests/assert_recording_not_named_for_another_state.sql`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `4f95e9c70cdf`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

Checked by the overnight coordinator (2026-12-12), against the warehouse it was built on.

- **Scans.** No secrets. No fabricated numbers: every evidence count in the seed comes from caption counts run on
  `bronze.bronze_event_youtube_transcript` the same night. Personal data: the only name added is the Coffee County,
  Tennessee mayor, a public official, in a channel title. Nothing deleted: the seed changes one row and adds 54; the
  bronze write-back macro was only dry-run, because it deletes 3 `int_events_channels` rows, and waits for the owner.
- **Correctness.** Each channel's state was checked three ways (titles, caption state counts and the county seat's
  name in the captions); all 6 target `jurisdiction_id`s exist in `int_jurisdictions`. The new test passed after the
  rebuild, and its rule matches `reading_units.other_state` (video part): ≥3 and ≥3× the filed state, "west virginia"
  as its own token, `\m…\M` boundaries so Kansas never matches inside Arkansas. It runs in about 7 s.
- **Scope.** Alabama only, by design: 83 flags elsewhere are mostly place names (Delaware County, Indiana) and go to
  #3329 to be reviewed first. The unit test inputs fix a real break from #3324/#3325 (compile error "node not found").
- **Rebuilt marts.** All PASS: final batch 69/69. Other children (topic_company_mention, meeting_video_kind, …)
  refresh on the next normal rebuild; their tests against the rebuilt parents were not run tonight.

Verdict: **approve**.
