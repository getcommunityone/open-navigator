---
pr: 5198
branch: feat/5197-ytdlp-channel-search
title: "feat(youtube): add yt-dlp ytsearch fallback for channel discovery"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: agent
head_sha: d281029c2
verdict: approve-with-nits
---

# PR Review: add yt-dlp ytsearch fallback for channel discovery

Closes #5197 (`SCRUM-3026`, story `OPS-2.1`).

- **Scope & reuse:** adds `scrapers.youtube.ytdlp_search.YtDlpSearch` (`ytsearch15:<query>`, `extract_flat=True`), reusing `meeting_query()` and `channels_from_videos()` from `vidnavigator_search.py`.
- **Safety & compliance:** no proxy rotation (respects `AGENTS.md` scraping rules); stops after 5 consecutive failures; `YTDLP_CHANNEL_SEARCH=0` disables it; `conftest.py` keeps tests offline.
- **Fallback gating:** invoked only when neither Google `search.list` nor VidNavigator is available to search for the place; candidates still flow through `title_names_other_government` and acceptance gates.
- **Docs:** updated `web_docs/docs/development/vidnavigator-youtube-search.md`.
- 🔴 None. 🟡 None.
- 🔵 Nits:
  - Consider adding a brief `channels.list` enrichment pass if `yt-dlp` fallback hits ever lack `video_count`/`channel_description` when a key comes back later.
- Tests: `test_ytdlp_search_5197.py` + `test_vidnavigator_search_4887.py` → 47 passed.

**approve-with-nits**: merge when the required checks are green.
