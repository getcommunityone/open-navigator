---
title: Nightly rebuild guard
sidebar_label: Nightly rebuild guard
description: Two checks for the nightly dbt rebuild, so it builds no protected model and never publishes a gold table that shrank (#1825).
---

# Nightly rebuild guard

Since the November 30, 2026 bronze drop, most models are **protected**: their bronze inputs are lossy or partial, and a
rebuild can empty or shrink a gold table that is correct now. The list and the reasons are in
[Bronze rebuild plan](bronze-rebuild-plan-2026-11-30.md). The nightly crawl's step 4 used
`dbt build --select +meeting_browse ...`, and a leading `+` rebuilds every ancestor, protected ones included. Step 5
then publishes to Neon. Issue: [#1825](https://github.com/getcommunityone/open-navigator/issues/1825).

`python -m hosting.nightly_guard` (`packages/hosting/src/hosting/nightly_guard.py`) gives step 4 two checks. Neither
writes anything, and neither connects to Neon.

## 1. Does the selection reach a protected model?

```bash
cd dbt_project && dbt parse && cd ..
python -m hosting.nightly_guard check-selection \
  --manifest dbt_project/target/manifest.json \
  --select "+meeting_browse +event_decision +event_meeting_document +job_claim +data_center_site +data_center_agenda_item +area_concern"
```

It reads dbt's `manifest.json` and walks each `+model` upstream, the same way `hosting.nightly_inventory` does
([Nightly build inventory](nightly-build-inventory.md)). It lists every protected model the selection would build.

The protected list is:

- every model tagged `protected_after_drop` (the tag in #1825's contract), plus
- any names in `--protected-file` (one model name per line; a Markdown list item such as ``- `bills` `` also counts).

**An empty list is never called safe.** If no model carries the tag and no file is given, the check exits 2. It does not
pass.

## 2. Did a gold table shrink?

```bash
python -m hosting.nightly_guard counts --manifest dbt_project/target/manifest.json --select "<same selection>" --out before.json
# ... dbt build ...
python -m hosting.nightly_guard counts --manifest dbt_project/target/manifest.json --select "<same selection>" --out after.json
python -m hosting.nightly_guard compare before.json after.json --max-shrink 0.10
```

`counts` takes exact `count(*)` of each selected model that is a table or incremental model in `gold`. It skips views
and other schemas. It reads `LOCAL_DATABASE_URL` (or `OPEN_NAVIGATOR_DATABASE_URL`) only, never a Neon URL.
`compare` fails when a table that had rows lost more than `--max-shrink` (a share; default 0.10, which is 10%) or
disappeared. A table that was empty or missing before can't shrink, and a new table isn't a shrink.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| 0 | Safe | Go on |
| 2 | The check couldn't run: no manifest, no protected list, an unknown model, or no local database URL | Fix the input. Don't build or publish |
| 3 | The selection builds protected models (they are printed) | Narrow the selection. Don't build |
| 4 | A gold table shrank or disappeared (printed with before and after counts) | Don't publish. Tell the owner |

## The tag and the selector (#1825, held for the owner's merge)

- **Tag.** The 315 protected models carry the dbt tag `protected_after_drop`, set in `dbt_project/dbt_project.yml`
  under each model's folder, one line per model. The list is the one in the
  [Bronze rebuild plan](bronze-rebuild-plan-2026-11-30.md). A test
  (`packages/hosting/tests/test_protected_after_drop_tags_1825.py`) fails if the tags and the plan's list differ. To
  take a model off the list once its bronze inputs are complete, remove its line in both places.
- **Selector.** `dbt build --selector nightly_safe` (`dbt_project/selectors.yml`) is step 4's selection (the ancestors of
  `meeting_browse`, `event_decision`, `event_meeting_document`, `job_claim`, `data_center_site`,
  `data_center_agenda_item` and `area_concern`) minus every tagged model. On 2026-12-16 it reaches 33 of the 86 models
  the old selection built, none of them protected. All seven end models are protected themselves, so the
  selector doesn't rebuild them; it rebuilds only their unprotected inputs.
- With the tag in the manifest, `check-selection` needs no `--protected-file`.

## Wired into `/nightly-crawl` (#1825)

Step 4 of [`.claude/commands/nightly-crawl.md`](https://github.com/getcommunityone/open-navigator/blob/main/.claude/commands/nightly-crawl.md)
lists the `nightly_safe` models (`dbt ls --selector nightly_safe`), runs `check-selection` and `counts` /
`compare` against that list (`--models-file`), then `dbt build --selector nightly_safe`. Step 5 waits for the
owner's word in the session before any Neon sync.

## Still to do (#1825)

- A fresh backup of gold and intermediate, streamed to Drive, before a rebuild that touches them (owner / laptop).
