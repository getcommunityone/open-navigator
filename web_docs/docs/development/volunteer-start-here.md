---
sidebar_position: 99
title: Volunteer start here
---

# Volunteer start here

**Issue:** [#3033](https://github.com/getcommunityone/open-navigator/issues/3033)  
**Status:** current guide (2026-12-14)

Welcome to CommunityOne Navigator. This page tells volunteer programmers how
to set up, pick an issue, run a spot-check, and open a pull request safely — without
touching production data or running paid AI jobs.

## 1. Get the code running locally

### Prerequisites

- **Python 3.11+** and **[uv](https://docs.astral.sh/uv/)** (`pip install uv` or see
  the [uv docs](https://docs.astral.sh/uv/getting-started/installation/)).
- **Node.js 20+** and **npm**.
- **Git**.

### Install

```bash
git clone https://github.com/getcommunityone/open-navigator.git
cd open-navigator
./install.sh           # macOS / Linux
# or on Windows PowerShell: .\install.ps1
```

> **Do not run `uv sync` from the repo root.** The root `pyproject.toml` is a uv
> workspace; `uv sync` installs only the `packages/*` libraries and skips the
> top-level runtime deps. Use `install.sh` / `install.ps1` instead.

### Start the three services

```bash
./start-all.sh
```

| Service | Port | URL |
|---|---|---|
| API (FastAPI) | 8001 | http://localhost:8001 |
| Web app (React + Vite) | 5173 | http://localhost:5173 |
| Docs (Docusaurus) | 3000 | http://localhost:3000 (off until you press Start docs) |

### Test database — never point at the live one

Volunteers run against a **local or test database**, not the production Neon
database. The `.env` file at the repo root sets `DATABASE_URL`. Before you start:

1. Copy `.env.example` to `.env`.
2. Set `DATABASE_URL` to a local Postgres connection (e.g. `postgresql://localhost/open_navigator_test`).
3. Run `pytest -x` to confirm the backend tests pass against your test database.

**Never set `DATABASE_URL` to the production Neon URL.** If you do not have a
local database, ask in the issue and the owner will help.

## 2. Pick a `volunteer` issue

Issues tagged **`volunteer`** are sized for a first contribution. Find them at:

> [Open issues labelled `volunteer`](https://github.com/getcommunityone/open-navigator/labels/volunteer)

Each issue has four parts: **Problem**, **Done when**, **Contract**, and **Read first**.
Read all four before you start. The **Contract** names every file, type, or API path the
change adds or touches, so the reviewer knows exactly what to check.

If you have a question, leave a comment on the issue before you start coding.

### Claiming an issue

Comment on the issue with the branch you will use:

> "Claiming: branch `fix/1234-short-slug`, volunteer. Scope: [one sentence]."

Do not start editing until you have commented. If the issue already has a claim
comment, pick a different issue.

## 3. Branch and commit rules

```bash
git checkout main && git pull
git checkout -b <type>/<issue>-<slug>
# e.g. fix/3031-budget-cap-default
```

Branch name format: `<type>/<issue>-<slug>`, where `<type>` is a
[Conventional Commit](https://www.conventionalcommits.org/) type (`feat`, `fix`,
`docs`, `chore`, `test`, `refactor`).

Commit messages also follow Conventional Commits:

```
fix(web): question menu keeps its full label (#3351)
```

## 4. Cost rules — no paid AI runs without the owner's yes

**Budget defaults to $0 for every volunteer run.** This means:

- Do **not** run any script that calls the OpenAI, Gemini, Anthropic, or other
  paid LLM APIs unless the issue explicitly says the owner approved it.
- Do **not** run WhisperX transcription or any GPU job. Those are expensive and
  run on the owner's paid Colab, not locally.
- Do **not** pool your own personal API keys with the project. Keep your keys
  to yourself; ask in the issue if the task genuinely needs a key.

Violations of the cost rules can charge the owner's billing account unexpectedly.
When in doubt, do not run it, and ask in the issue.

## 5. Privacy rules

- Never display fabricated, dummy, or placeholder data in the UI or in tests that
  touch served paths.
- Private residents shown in meeting transcripts appear only as "First L." — never
  enrich them with addresses, employers, or social accounts.
- Keep test fixtures in `tests/`; never let realistic-looking numbers leak into a
  served code path.
- Read [Privacy and data ethics](./privacy-and-data-ethics.md) before writing
  any code that touches meeting transcripts or speaker names.

## 6. Spot-check before you open a PR

After implementing the change, verify it works against your local services:

1. **Run the focused tests** for the files you changed:
   ```bash
   pytest tests/path/to/test_file.py -v
   # or for the frontend:
   cd web_app && npx vitest run src/path/to/component
   ```
2. **Run the TypeScript type-check** if you touched `web_app/`:
   ```bash
   cd web_app && npx tsc --noEmit
   ```
3. **Run lint** for Python files:
   ```bash
   ruff check packages/ api/
   ```
4. **Open the app** at http://localhost:5173 and check the page the issue covers
   looks correct.

## 7. Open a pull request

```bash
git push -u origin <your-branch>
gh pr create --base main --title "<type>(<scope>): <description> (#<issue>)" \
  --body "Closes #<issue>"
```

Your PR description must say `Closes #<issue>` so GitHub links it. Fill in
**Why** (the problem), **What changes** (what you did), and **Verification** (what
you ran and saw).

The CI checks that run:
- **Frontend Build** (TypeScript + Vite)
- **Documentation Build** (Docusaurus)
- **Backend Tests** (Python)
- **API Types** (OpenAPI → TypeScript)
- **PR conventions** (checks the linked issue has all four parts)

A reviewer will look at your PR. Address any comments and push fixes to the same
branch (do not force-push; just add commits).

## 8. What happens next

The owner or a maintainer will review and squash-merge the PR when it is green and
the review passes. You do not need to merge it yourself.

## Questions?

Leave a comment on the issue, or on [#3033](https://github.com/getcommunityone/open-navigator/issues/3033).
