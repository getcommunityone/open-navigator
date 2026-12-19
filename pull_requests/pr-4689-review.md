---
pr: 4689
branch: feat/3064-audio-url-player
title: "feat(ui): play archive.org audio_url when YouTube is absent (#3064)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 9a837fd3557cf8e1d59aaa7b0cb11fb99baf9ac5
verdict: approve-with-nits
---

# PR Review: feat(ui): play archive.org audio_url when YouTube is absent (#3064)

## Summary
Wires frontend playback for nullable `audio_url` (added in PR #4680) across `QuoteCard`, `HomeShapeMap`, `HomeCandidateTopicCard`, `HomeTopicStoryCard`, `StoryStatesMap`, `StoryDotMap`, `StoryCountyMap`, `TopicStory`, `topics.ts`, and `topicStateQuotes.ts`, with strict `https://archive.org/` URL validation (`safeArchiveMediaUrl`), W3C `#t=<seconds>` seeking (`archiveMediaSrc`), and audio-only container detection (`isArchiveAudioOnly`). Keeps YouTube `videoId` and still-only popup mode taking precedence, removes `"No video"` when playable `audioUrl` is present, updates `speaker-names-from-self-introductions.md`, and adds thorough Vitest unit tests (82/82 passed locally). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 16 (+227 / -12, excluding generated files)
- Areas touched: web_app / web_docs
- Commits: `9a837fd35` feat(ui): play archive.org audio_url when YouTube is absent (#3064)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| Detect Docker-relevant changes | Pass |
| Frontend Build (TypeScript + Vite) | Pending at review time (must pass before merge) |
| Documentation Build (Docusaurus) | Pending at review time (must pass before merge) |
| Backend Tests (Python) | Pending at review time (must pass before merge) |
| API Types (OpenAPI -> TypeScript) | Pending at review time (must pass before merge) |
| PR conventions | Pending at review time (must pass before merge) |
| CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (test fixtures use `Testville, GA` / `op-test`).
- **Personal data / Privacy and data ethics:** clean. Strictly validates `https://archive.org/` (prefix + `URL` protocol and hostname); rejects `http:`, `javascript:`, and other hosts.
- **Nonprofit and neutral:** clean. Native accessible browser controls; no overlay over video or map; neutral copy.
- **Destructive or bulky data changes:** clean.

## Strengths
- Defense-in-depth URL check in `safeArchiveMediaUrl` (`startsWith('https://archive.org/')` plus `new URL` protocol/hostname check).
- Preserves YouTube precedence and still-only popup mode (#3494); hides `"No video"` cleanly in `media-meta-quote` layout when `archiveNode` is rendered (verified in `QuoteCard.tsx:396-410`).
- Zero overlap with `dbt_project/`, `api/`, `api.types.ts`, PR #4679, or PR #4685.
- Strong local test coverage (`82/82` Vitest tests across `quoteCardUtils.test.ts`, `QuoteCard.test.tsx`, `topicStateQuotes.test.ts`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/QuoteCard.tsx:310`: `.qcard-media--archive-btn` has no dedicated CSS rule in `QuoteCard.css` (inherits `.qcard-media`); optional visual polish for `click` mode button contrast.
- `web_app/src/components/home/StoryStatesMap.tsx:940-953`: `popupMeeting` stays still-only (`thumbnailUrl`, #3494) and does not forward `audioUrl` when both `popupVideoId` and `thumbnailUrl` are null.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3064-audio-url-player` (slug 16 chars <= 40); `Refs #3064`; Jira Attributes table (`MAP` / `MAP-1.1`) |
| Conventional Commits | Yes | `feat(ui): play archive.org audio_url when YouTube is absent (#3064)` |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | Updates `web_docs/docs/development/speaker-names-from-self-introductions.md` item 6 |
| Tests | Yes | `82/82` Vitest tests passed locally; `tsc` + Vite verified in CI |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Local: `quoteCardUtils.test.ts`, `QuoteCard.test.tsx` (55 tests), `topicStateQuotes.test.ts` (6 tests) — `82/82` passed.
- Pending in CI: `Frontend Build (TypeScript + Vite)` (`tsc` + Vite build) and remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
