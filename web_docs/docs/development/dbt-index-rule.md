---
sidebar_position: 46
title: dbt indexes that survive a rebuild
description: Declare indexes with dbt's indexes config or an unnamed post_hook, never a fixed-name create index if not exists (#2900).
---

# dbt indexes that survive a rebuild

Issue [#2900](https://github.com/getcommunityone/open-navigator/issues/2900). Decision recorded 2026-12-09.

## The rule

Never write `create index if not exists <fixed_name> on {{ this }} ...` in a model's `post_hook`.

- **Plain column indexes** go in the model config: `indexes=[{'columns': ['state_code', 'meeting_year']}]`. Add
  `'type': 'gin'` or `'gist'` when the index uses a method (`{'columns': ['service_tags'], 'type': 'gin'}`).
- **Expression indexes** (`to_tsvector(...)`, `lower(...)`) can't go in `indexes`, so use an unnamed post_hook:
  `"create index on {{ this }} using gin (to_tsvector('english', coalesce(title, '')))"`.
- Put the reason in a Jinja `{# ... #}` comment, never `--` inside the `config()` call (that breaks Jinja).
- A model configured in a `schema.yml` uses the same keys (`indexes:` list, `post_hook:` list).

## Why

On a rebuild dbt builds the new table while the old one still exists, so the fixed index name is taken. `create index
if not exists` sees the name and does nothing. Then dbt drops the old table, and its indexes go with it. The rebuilt
table has no index. `meeting_body_type`, `data_center_meeting_lean` and `homeless_resource` lost theirs this way.
dbt's `indexes` config and an unnamed `create index` both get a fresh name on each new table, so nothing collides.

Nothing reads index names, so the generated names are safe. The macro `ensure_search_indexes` is separate: it runs on
`on-run-end` against the live table and is the right place for an index that must outlive a rebuild by name.
