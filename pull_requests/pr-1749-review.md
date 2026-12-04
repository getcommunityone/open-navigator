---
pr: 1749
issue: 1118
branch: fix/1118-hf-repos-create
title: "fix(deploy): the HF deploy script creates the Space with `hf repos create`"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Fable 5.2, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(deploy): the HF deploy script creates the Space with `hf repos create`

## Summary

The deploy script created the Space with `hf repo create … --space_sdk docker … || true`. The PR changes the line to
`hf repos create … --space-sdk docker`, which fixes the removed command group that #1118 reports and a wrong option
name the issue did not know about. A test has the installed CLI parse the script's own line, and the same check was
made by hand against huggingface_hub 2.5.0. Nothing blocks. The limit of the proof is plain: the CLI accepts the
command line, but no Space was created, because a deploy is the owner's call.

## Scope of Change

- Files changed: 3 (+65 / -5), plus this review file
- Areas touched: packages (hosting script and its tests), web_docs
- Commits: 75fa8a0 fix(deploy): the HF deploy script creates the Space with `hf repos create`
- Range reviewed: merge base with `main` (9ce0f3f)..75fa8a0

## CI Status

| Check | Status on 75fa8a0 |
|---|---|
| Frontend Build (TypeScript + Vite) | running when this was written |
| Documentation Build (Docusaurus) | running when this was written |
| Backend Tests (Python) | running when this was written |
| API Types (OpenAPI -> TypeScript) | running when this was written |
| PR conventions (linked issue) | running when this was written |

Local, on 75fa8a0: `REQUIRE_DB_TESTS=1 python -m pytest -q -p no:cacheprovider` 3936 passed, 82 skipped (main: 3934
passed, 82 skipped), which includes `packages/hosting/tests`. `bash -n` on the script clean. `ruff check` on the new
test clean. By hand, parsing only: the old line exits 2 on huggingface_hub 1.33.0 (`No such option '--space_sdk'`) and
fails on 2.5.0 (`No such command 'repo'`); the new line exits 0 on both.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The test sets `HF_TOKEN` to an empty string and `HF_HUB_OFFLINE=1` for the child process; no token
  is read.
- Fabricated data in a served path: clean (no served path).
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean. Nothing was deployed.

## Strengths

- The test reads the line from the script, so the script and the test cannot drift, and it fails on either mistake
  (group name or option name) with the CLI's own message.
- It needs no network: with `--help` added the CLI parses the options and exits before any call.
- The comment above the line said the opposite of the truth (`--space_sdk` is right, `--space-sdk` was the old
  form); it is corrected, and says why the `|| true` makes a wrong line silent.
- The guide's manual steps used `huggingface-cli`, which 2.x no longer ships; they now match the script.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **No Space was created.** "A dry run shows no error" in #1118 is met only as far as the CLI accepting the command
   line. What the Hub answers (for example to `--exist-ok` on an existing Space) was not seen. The next real deploy
   shows it; the line still ends in `|| true`, so a refusal there does not stop a deploy to an existing Space.
2. **CI checks one CLI version.** `requirements.txt` has `huggingface-hub>=0.20.0`, which resolves to 1.33.0 today
   because of other pins, so the test in CI parses with 1.33.0. 2.5.0 was checked by hand in a scratch venv. If the
   deploy machine has a version older than the one that introduced `hf repos`, the new line would fail there; the
   script installs `huggingface-hub` unpinned when `hf` is missing, so that is unlikely.
3. **`hf whoami` in the same script is also not a command** (1.33.0 and 2.5.0 both say `No such command 'whoami'`;
   it is `hf auth whoami`). The login check therefore always reports "not logged in". Out of #1118's scope; logged as
   #1750.

### 🔵 Nits / suggestions (Minor)

1. The second test skips when `hf` is not next to the Python that runs pytest. `huggingface-hub` is in
   `requirements.txt`, so CI has it; a machine without it still runs the first test, which checks the words.
2. The test replaces `${HF_USERNAME}` and `${SPACE_NAME}` by text and fails on any other `$`, so a new variable on
   that line needs the test updated. Intended.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1118-hf-repos-create`; `Closes #1118`; the issue has the four parts; follow-up #1750 |
| Conventional Commits | Yes | `fix(deploy): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | The test is in `packages/hosting/tests`; nothing in top-level `scripts/` |
| Docs | Yes | `deployment/huggingface-spaces.md` |
| Tests | Yes | Both tests failed before the fix |
| Shared libraries | Yes | `packages/hosting/tests` and the full suite ran |
| Publishes outside the repo | n/a | The script was changed, not run; merging and deploying are the owner's |

## Test Coverage

Covered: the words of the Space-creation line, and the installed CLI accepting it. Not covered: the call to the Hub,
the rest of the script's `hf` commands (#1750), and CLI versions other than the two named.

## Verdict

approve-with-nits. Nothing must change first. The owner merges, and deploys when they choose.
