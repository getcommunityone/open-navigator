---
title: Keeping keys out of logs
description: How API keys and tokens are kept out of log lines, what is covered, what is not, and what to do when a key has leaked.
---

# Keeping keys out of logs (#878)

Client libraries put credentials in the request URL. The YouTube Data API sends its key as `?key=…`, and when a call
fails, the error message quotes the whole URL. Logging that error wrote the key into
`data/cache/batch_jobs/launch_catalog_*.log`.

## What does it

`packages/core-lib/src/core_lib/redact.py`:

- `redact_secrets(text)` replaces credentials with `***` and keeps the rest of the line. It covers credential
  parameters (`key=`, `api_key=`, `access_token=`, `token=`, `client_secret=`, `password=`), authorization headers
  and bearer tokens, recognisable key shapes (Google `AIza…`, `sk-…`, `hf_…`, GitHub tokens), and the value of any
  environment variable named like a credential (`…_KEY`, `…_TOKEN`, `…_SECRET`, `…PASSWORD`) that is at least twelve
  characters long.
- `install_log_redaction()` applies it to every loguru message in the process, whatever sinks are added later.
- The list of environment values is built once and reused while the environment stays the same; a variable that is
  added, removed or changed makes the next call build it again (#4513). Building it for every line made each log line
  cost 4 to 15 ms, and the batch-jobs status call, which redacts hundreds of tail lines, took 18 to 48 s.

It is installed by `configure_youtube_loader_logging` (the YouTube loaders), by `scrape_youtube_channels`, by
`core_lib.logging.setup_logging`, and (#882) at the start of `main()` in the other long-running batch entry points:
`llm.gemini.meeting_transcript_policy` (the analysis pipeline), `backfill_jurisdiction_transcripts`,
`backfill_transcripts`, `load_missing_county_channels` and `api.batch_jobs.batch_job_status`. The channel scraper's
error line also redacts the error text directly.

## Log tails the API serves (#882)

`GET /api/batch-jobs/launch/log` (and the launch-log signals read for the dashboard) and
`GET /api/deployments/{job_id}/log` pass every line through `redact_secrets` before returning it. The response
shapes are unchanged; a credential value is replaced by `***`. The API already depends on `core_lib`, so the helper
is imported, not vendored. A key already written to a file stays in the file, but is not shown on screen.

## Why the runner does not filter child output (#882)

`api/routes/batch_jobs.py` hands the log file to the child as its stdout, so the operating system writes to it
directly. Filtering before the file would put the API (or a helper process) in the middle of a pipe, and a launch
would then die or stall with it when the API restarts; today a launch outlives the API. So the file keeps what the
child wrote, and the fixes are at the two ends: loguru messages are redacted at the source (entry points above), and
every tail is redacted when read. The deployment orchestrator (`hosting.deploy.run_deployment`) runs each step as a
subprocess whose output goes to a step log, so it falls under the same rule: its logs are redacted when served.

## Adding it to a new entry point

```python
from core_lib.redact import install_log_redaction

def main() -> None:
    install_log_redaction()
    ...
```

## What is not covered

- **Output that does not go through loguru.** A library that prints or uses the standard `logging` module writes
  straight to the batch log file. It is blanked when the tail is served, but the file keeps it; wrap that call's
  error text in `redact_secrets` to keep it out of the file too.
- **Tracebacks.** `logger.exception` renders the traceback separately from the message. Where an error's text can
  carry a URL, log it with `logger.error` and the error's text.
- **Log files written before this change.** They are not rewritten.
- **Reading the files directly.** The tail endpoints redact; `cat` on the file does not.

## When a key has leaked

1. Rotate it at the provider. For the YouTube Data API: Google Cloud Console, APIs and Services, Credentials.
2. Put the new key in `.env` and restart the services.
3. Treat the old log files as sensitive: delete them or keep them private. Find them with:

   ```bash
   grep -rl "key=AIza" data/cache/batch_jobs/ logs/ 2>/dev/null
   ```

4. If the key was pasted anywhere outside the machine, rotating is the only fix.
