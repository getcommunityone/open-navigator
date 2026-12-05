---
pr: 1889
issue: 1887
verdict: approve
---

# PR #1889 Review — Viral Topic Signals (#1887)

## Checklist
- **Privacy & data ethics:** 🟢 Pass — `viral_signals.py` extracts `H:MM:SS` / `M:SS` timestamps from `commentThreads.list` in memory and persists only `(video_id, timestamp_seconds, timestamp_label, mention_count)`. Commenter names, channel IDs, comment IDs, and comment text are never stored or logged.
- **No fabricated data:** 🟢 Pass — `viral_meeting_signal` scores only real videos with `view_count >= 500` and `view_z_score >= 2.0` against channels with `>= 5` videos and `stddev_samp(view_count) > 0`. Evidence summaries are built from real warehouse numbers.
- **Medallion & contracts:** 🟢 Pass — `bronze` -> `staging` -> `intermediate` -> `marts` -> `public` (`publish_public_serving`), explicit PK `video_id`, `state_code` and `state` present, no `dim_`/`fact_` naming.
- **Packages vs scripts:** 🟢 Pass — new Python collector lives in `packages/scrapers/src/scrapers/youtube/viral_signals.py` with unit tests in `packages/scrapers/tests/test_viral_signals.py`.
- **Docs:** 🟢 Pass — `web_docs/docs/development/viral-topic-signals.md` added in the same PR.

## Verification
- `pytest packages/scrapers/tests/test_viral_signals.py tests/test_curated_topics_seed.py tests/test_api_topics.py tests/test_api_topic_viral.py` — 23 passed.
- `dbt seed --select curated_topics && dbt build --select stg_youtube__video_stats_snapshot stg_youtube__comment_timestamp int_youtube__channel_view_baseline int_youtube__comment_timestamp_cluster viral_meeting_signal` — PASS=23, WARN=0, ERROR=0.
- `npm run build` (`tsc && vite build`) — succeeded.
