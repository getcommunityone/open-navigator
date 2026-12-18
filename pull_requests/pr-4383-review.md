---
pr: 4383
branch: feat/4382-docs-on-demand
title: "feat(hosting): keep the local docs site off until someone presses Start docs"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent review against .claude/review-rubric.md)
head_sha: 7c66d3e69c0451bb21309dd6ccf3a1ad9d59ce49
verdict: approve-with-nits
---

# PR Review: keep the local docs site off until someone presses Start docs

## Summary

Closes #4382. `./start-all.sh` no longer starts Docusaurus. Port 3000 runs `python -m hosting.docs_launcher`, a
stdlib page with one Start docs button; a press frees the port and runs `npm start` there, and the page opens the
requested docs page once they answer. `--with-docs` starts the docs at once, `--no-docs` leaves the port empty.
AGENTS.md records the owner's rule (2026-12-17).

## Checked

- **Rules:** the AGENTS.md change records the owner's own ask in this session, with date and issue. New Python lives in
  `packages/hosting` as a `python -m` module (no `scripts/`), logs with loguru. Docs updated in the same PR
  (start-all, port-guide, quickstart, volunteer start, for-developers).
- **Safety:** the page binds 127.0.0.1 only. A press needs a localhost Host header and, when an Origin is sent, the
  same origin, so another website can't start the docs (test covers the refusal). Responses are `no-store`.
- **Start-up:** `check_service` uses `curl -s` without `-f`, so the button page's 503 counts as answering. The
  background path runs the launcher after `source .venv/bin/activate`, and `PYTHONPATH` adds `packages/hosting/src`.
  The stale-process pattern now includes the launcher, so a rerun frees port 3000.
- **Real run:** in a headless browser at 390 px, the press opened "Which port to use" about 65 s later. Under a load
  average near 40 the first build took over four minutes; the page now says it can take longer on a busy machine.
- **Tests:** `packages/hosting/tests/test_docs_launcher_4382.py` and `tests/test_start_all_787.py`, 13 passed; CI green.

## Nits

- `stop-all.sh` stops every `hosting.docs_launcher` process on the machine, not only this checkout's. Fine for one
  developer per machine.
- `start-all.ps1` was not run (no PowerShell here); its change mirrors the bash one.
- The issue's contract named header values `off`/`starting`; the header carries a run number instead. A dated line
  on the issue records the change.
