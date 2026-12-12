---
pr: 3331
branch: docs/3289-port-guide
title: "docs(development): the port guide points at web_app, web_docs, the API and start-all (#3289)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c2eee89fcb9e028f5fda0ad38083054731a13c47
verdict: approve
---

# PR Review: docs(development): the port guide points at web_app, web_docs, the API and start-all (#3289)

## Summary

Automated review (#648) for PR #3331 on `docs/3289-port-guide`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/docs/development/port-guide.md`

## CI Status

See the PR checks on `c2eee89fcb9e`.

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

Checked by the overnight coordinator (2026-12-12).

- Every path and command on the page exists on main: `web_app/src/pages/HomeV9.tsx` (route `/` in `App.tsx`),
  the `/api` proxy to 8001 in `web_app/vite.config.ts`, `python main.py serve`, `npm run dev` (web_app), `npm start`
  (web_docs), `./start-all.sh --no-docs`, and `/health` on the API.
- Both links resolve (`./start-all.md`, `../architecture.md`). The route and `sidebar_position` are unchanged.
- No deletion instruction remains (the old `rm -rf website/` option is gone). Docs only; no scans apply.

Verdict: **approve**.
