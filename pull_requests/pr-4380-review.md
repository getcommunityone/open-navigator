---
pr: 4380
branch: feat/4369-story-cards
title: "feat(web_app): show top stories as large picture cards with the words over them"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 2c8aa75faa877bb0bcd69bdf7132e0a27a95ad50
verdict: approve-with-nits
---

# PR Review: feat(web_app): show top stories as large picture cards with the words over them

## Summary

Automated review (#648) for PR #4380 on `feat/4369-story-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/llm_model_price.csv`
- `packages/llm/src/llm/gemini/story_pictures.py`
- `packages/llm/src/llm/usage/prices.yaml`
- `packages/llm/tests/test_story_pictures_4369.py`
- `pull_requests/pr-4380-review.md`
- `web_app/public/story-photos/airports-400.webp`
- `web_app/public/story-photos/airports.webp`
- `web_app/public/story-photos/animals-400.webp`
- `web_app/public/story-photos/animals.webp`
- `web_app/public/story-photos/arts-400.webp`
- `web_app/public/story-photos/arts.webp`
- `web_app/public/story-photos/bars-and-restaurants-400.webp`
- `web_app/public/story-photos/bars-and-restaurants.webp`
- `web_app/public/story-photos/bike-lanes-400.webp`
- `web_app/public/story-photos/bike-lanes.webp`
- `web_app/public/story-photos/budget-and-taxes-400.webp`
- `web_app/public/story-photos/budget-and-taxes.webp`
- `web_app/public/story-photos/buses-400.webp`
- `web_app/public/story-photos/buses.webp`
- `web_app/public/story-photos/chickens-400.webp`
- `web_app/public/story-photos/chickens.webp`
- `web_app/public/story-photos/city-hall-400.webp`
- `web_app/public/story-photos/city-hall.webp`
- `web_app/public/story-photos/construction-400.webp`
- `web_app/public/story-photos/construction.webp`
- `web_app/public/story-photos/data-centers-400.webp`
- `web_app/public/story-photos/data-centers.webp`
- `web_app/public/story-photos/events-400.webp`
- `web_app/public/story-photos/events.webp`
- `web_app/public/story-photos/fire-and-ambulance-400.webp`
- `web_app/public/story-photos/fire-and-ambulance.webp`
- `web_app/public/story-photos/gas-stations-400.webp`
- `web_app/public/story-photos/gas-stations.webp`
- `web_app/public/story-photos/health-care-400.webp`
- `web_app/public/story-photos/health-care.webp`
- `web_app/public/story-photos/housing-400.webp`
- `web_app/public/story-photos/housing.webp`
- `web_app/public/story-photos/laws-400.webp`
- `web_app/public/story-photos/laws.webp`
- `web_app/public/story-photos/libraries-400.webp`
- …and 50 more

## CI Status

See the PR checks on `2c8aa75faa87`.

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

**approve-with-nits**
