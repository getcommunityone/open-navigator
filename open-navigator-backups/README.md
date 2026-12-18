# Local Postgres dump landing (not in git)

Large `make backup` / `make restore` dumps land here, then go to Google Drive.
Contents are gitignored (`open-navigator-backups/**`).

**Do not replace this directory with a symlink to an unmounted Drive path.**
When the mount is missing, pytest collection of the repo root raises
`OSError: [Errno 19] No such device` (#612). Prefer a bind mount into this
directory when Drive is available (`make setup-backup-drive`), or set
`BACKUP_DIR` to the mounted Drive path.

`ln -sfn <Drive folder> open-navigator-backups` is wrong while this path is a
real directory: it creates a nested link *inside* the folder and leaves dumps
on the local disk while setup still looks ready (#4377).
