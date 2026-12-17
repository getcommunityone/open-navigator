---
sidebar_position: 16
title: Where data is stored
description: Where CommunityOne Navigator keeps its raw downloads, warehouse, production database and published datasets today, what never gets deleted, and which compute runs need the owner's yes.
---

# Where data is stored

This page says where the project keeps its data today and which rules apply. It replaced an early plan from the
project's first months (#3290), summarized at the end under [The early plan](#the-early-plan-superseded); that plan is
not current practice.

## Where each kind of data lives

| Data | Where | Rule |
|---|---|---|
| Raw downloads and caches (transcripts, agendas, PDFs, crawl output, backups) | `data/cache/` on the working machine | **Kept.** Never delete `data/cache/` or tell anyone to (`CLAUDE.md`, Database Access). Raw data is what every rebuild starts from. |
| The warehouse: `bronze` (everything a source gives, as given), `gold`, and `public` (the served views) | PostgreSQL on `localhost:5433`, databases `open_navigator` and `openstates` | Transformations run in dbt; the API reads `public` ([context engineering](../development/context-engineering.md)). |
| The production database the site reads | Databricks Lakebase | Refreshed only when the owner says so. See [Production database on Databricks Lakebase](./lakebase-production.md). Neon is for development only. |
| Published datasets | Hugging Face datasets | Upload structured files (Parquet), not thousands of single files. See [Hugging Face file limits](../guides/huggingface-limits.md); Hugging Face publishes its current storage limits at https://huggingface.co/docs/hub/storage-limits. Publishing outside the repository waits for the owner (`AGENTS.md`). |
| Code, docs and small seed files | This GitHub repository | No data dumps and no secrets in git. |

## What never happens

- **No deleting raw data to save space.** If the disk runs short, say so and stop; don't clear `data/cache/` or bronze
  tables. Bronze keeps a source's records whole; privacy is applied where data is served (`AGENTS.md`, Privacy).
- **No copy is removed until the backup is confirmed** on the storage service itself, not only on a mounted drive.
- **No rebuild that replaces served tables from a thinner source.** Compare the source and served row counts first.

## Compute that needs the owner's yes

- **GPU runs** go to the owner's Colab only, never the Kaggle account, and each paid run starts only on the owner's
  explicit yes. Usage is read before and after. See [GPU compute decisions](../development/gpu-compute-decisions.md).
- **Paid model calls** (Gemini, Claude and other paid endpoints) need the owner's yes for each run, with a cost cap.
- Recorded outputs and CPU come first: a paid run is for what they can't answer.

## The early plan (superseded)

The first version of this page, written for a single-topic research prototype, proposed a "download, extract, upload,
delete" pipeline: keep almost nothing locally, filter documents for one topic and discard the rest, store everything on
Hugging Face as free and unlimited, and process on free Colab or Kaggle GPUs. Its storage estimates and step-by-step
scripts referred to files that no longer exist.

None of that is current practice: raw data is kept, the warehouse holds every topic, Hugging Face has published limits,
and GPU and paid runs follow the rules above. The old text is in the repository history (this file before #3290).
