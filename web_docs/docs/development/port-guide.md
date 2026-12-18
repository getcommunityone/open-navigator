---
sidebar_position: 12
title: Which port to use
description: The local app runs three services, the web app on 5173, the API on 8001 and the docs on 3000; start them all with ./start-all.sh.
---

# Which port to use

The local app is three services. Start all of them with `./start-all.sh` (see
[Starting and stopping the local app](./start-all.md)); it frees the ports first and checks that each one answers.

| Open | Port | What it is | Code |
|---|---|---|---|
| http://localhost:5173 | 5173 | The web app (React and Vite): the home page with the topic maps, search, browse, places and meetings | `web_app/`, home page `web_app/src/pages/HomeV9.tsx`, routes `web_app/src/App.tsx` |
| http://localhost:8001/docs | 8001 | The API (FastAPI); `/docs` is its interactive reference | `api/`, started by `python main.py serve` |
| http://localhost:3000 | 3000 | This documentation site (Docusaurus), off until you press **Start docs** there | `web_docs/`, pages in `web_docs/docs/` |

## Which one do I want?

- **To use or check the site, open port 5173.** The web app sends every `/api` request to the API on port 8001
  (`web_app/vite.config.ts`), so the API has to be running too. `./start-all.sh` starts both.
- **To call or read the API directly, use port 8001.** `http://localhost:8001/health` answers when it is up.
- **To read these guides, open port 3000 and press Start docs.** The docs site has no app features; it only shows the pages in
  `web_docs/docs/`.

Port 3000 looking nothing like the app is expected: it is a different site.

## Starting one service on its own

`./start-all.sh` is the supported way, and `./start-all.sh --with-docs` starts the docs site too. When you need just one
service (for example after changing only the docs):

```bash
cd web_app && npm run dev          # web app, port 5173
cd web_docs && npm start           # docs, port 3000
source .venv/bin/activate && python main.py serve   # API, port 8001 (from the repository root)
```

A port that is already taken usually means an old copy is still running. Run `./start-all.sh` again: it stops this
repository's leftover dev processes and frees 3000, 5173 and 8001 before it starts anything.

## More

- [Architecture overview](../architecture.md): how the web app, the API and the docs fit together.
- `CLAUDE.md`, "Running Locally": the same three services and ports.
