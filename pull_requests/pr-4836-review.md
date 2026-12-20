---
pr: 4836
branch: perf/3479-offload-shared-disk-cache
title: "perf(api): offload SharedDiskCache I/O to worker thread (#3479)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: perf(api): offload SharedDiskCache I/O to worker thread (#3479)

## Summary
Offloads `SharedDiskCache.prune_other_versions`, `get`, and `put` (including `_prune_size()`) in `packages/core-lib/src/core_lib/http/response_cache.py` (+5/-3) to worker threads via `asyncio.to_thread(...)`, adds `test_shared_disk_cache_ops_do_not_block_event_loop` in `packages/core-lib/tests/test_response_cache.py` (+64), and updates `web_docs/docs/development/home-topic-request-budget.md` (+16/-3) with the 2026-12-19 live `dev` benchmark under load average `19.87`. Refs #3479.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Pure event-loop offload + test + benchmark doc.
- **Thread safety:** Clean. `SharedDiskCache` holds only immutable attributes and uses atomic `NamedTemporaryFile` + `os.replace`, `missing_ok=True`, and `OSError` guards; `self.cache.*`, `_inflight`, `_vtag()`, `_ttl()`, and clock calls stay on the event-loop thread.
- **Conventions & sync:** Clean. Branch `perf/3479-offload-shared-disk-cache` (slug 25 chars), `Refs #3479`, Jira Attributes table (`2026-Q4/TRIAGE` / `SCRUM-2272`), `jcbowyer` (`Trusted author` passed), docs updated in same PR.

## Verification
- Full diff, `SharedDiskCache` implementation on `origin/main`, and issue #3479 inspected directly.
- Author reported: `pytest` (`30 passed`), `ruff` clean, and live `dev` timings (`yoy` `17.783s` cold, `caption-facts` `14.438s` cold, `100001/states` `10.965s` cold, 20-parallel warm burst `0.297s` all HTTP 200).
- Wait for CI checks to pass green and update branch if `BEHIND` blocks merge.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- An in-flight `put(old_vtag, ...)` finishing right after `prune_other_versions(new_vtag)` leaves one unreferenced file until the next prune or `_prune_size()` (never served under `new_vtag`).
