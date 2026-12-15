---
sidebar_label: release history
title: Release History
description: Where Open Navigator's releases are listed, and how each one is tied to a Postgres backup.
---

# Release History

The release notes live on
[GitHub Releases](https://github.com/getcommunityone/open-navigator/releases), one per tag (`v1.0.0`, `v1.1.0`,
patches like `v1.0.1`). `python -m hosting.release publish` writes them from the commits between two tags. How versions
are numbered, tagged, deployed and patched is in [Release process](release-process.md) (#3594).

No release has been tagged yet. The first, `v1.0.0`, is planned for 2027-01-01. Until it is tagged, the running site
reports `dev` (or a `git describe` string) on `GET /api/version`, not a version number.

> This is the **project-level** release log. For the jurisdiction-discovery
> component history see [its changelog](archive/changelog.md).

## Backups

**Each tagged release is paired with a Postgres backup** of the warehouse
(`open_navigator` + `openstates`) so the code at a tag can be reproduced against the
exact data it shipped with. See
[Releases & Data Versioning](../quickstart.md#releases--data-versioning) in the Quick
Start guide for the `make backup` / `make restore` workflow.

- `make backup` / `make restore` write version-stamped `pg_dump` snapshots
  (`<db>_<version>_<date>_<sha>.dump`) to a Google Drive for Desktop folder via a WSL symlink
  (`open-navigator-backups` → `I:\My Drive\open-navigator-backups`), which Drive syncs
  off-machine automatically. Shared folder:
  [open-navigator-backups on Google Drive](https://drive.google.com/drive/folders/1m1kCoY5oM9xlnKKi9u2wfgaXVaKZSWwp?usp=sharing).
- Versioned warehouse snapshots land under `releases/` and `snapshots/` once `make backup` runs with the
  [local Drive symlink](../quickstart.md#google-drive-folder-one-time-setup) in place.
- Check free space on C: before a backup: the WSL disk grows on C:.
