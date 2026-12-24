---
pr: 5229
branch: feat/3345-meeting-metadata-check
title: "feat(meetings): check the place and date heard against the government on file (#3345)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (the author's own session)
head_sha: 7f1980c583b45352a9a900567f1cd5c37504f9e9
verdict: approve-with-nits
---

# PR 5229 review

## Blocking

None.

## Checked

- **Paid reads are not repeated.** A recheck looks for `pass2-v1` and `pass2-v5` reports and keeps the version that was paid for (`test_meeting_date_heard_3345.py`).
- **dbt, local warehouse.** Final build PASS=24, no errors: the unit test (one meeting per answer), `assert_meeting_metadata_reviewed_3345` and `assert_youtube_attribution_override_applied` pass. 610 reads: 535 agree, 58 heard no place, 12 a room, 3 differ (all reviewed), 2 not placed.
- **No rows lost.** After the rebuild, sides 1,321, turns 369,884 and votes 5,293, each with its foreign key to `meeting_reading`.
- **Attribution.** 2,862 videos changed place and 351 left `meeting_video_jurisdiction`; all 351 and 2,746 of the changes have a reviewed override, most of them merged earlier and not built until now. 43,813 rows are new videos from the catalog job.
- **Privacy.** The table holds places, public bodies and dates, no speaker names. No page shows it.

## Nits

- `meeting_reading_turn` took about 55 minutes to rebuild. It is not in the nightly job; plan for that before rebuilding `meeting_reading`.
- `date_check` can't be judged on real reads until the next paid read returns a date. The unit test covers it until then.
- The Russell County (AL) meeting `wlU4FGDBSbg` stays under Phenix City: it isn't in the YouTube list the override seed works on.
