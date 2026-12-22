#!/usr/bin/env bash
# Backfill published_at / event_date / event_time from yt-dlp metadata for bronze rows
# where both event_date and published_at are NULL (see sql/preview_bronze_youtube_blank_publish_dates.sql).
#
# Usage (repo root):
#   ./packages/scrapers/src/scrapers/youtube/run_backfill_bronze_youtube_publish_dates.sh --dry-run --limit 20
#   ./packages/scrapers/src/scrapers/youtube/run_backfill_bronze_youtube_publish_dates.sh --states AL,GA,IN,MA,MT,WA,WI --sleep 3 --extract-retries 4
#   ./packages/scrapers/src/scrapers/youtube/run_backfill_bronze_youtube_publish_dates.sh --cookies-from-browser chrome --sleep 4
#
# Resolves DB URL like other scripts: OPEN_NAVIGATOR_DATABASE_URL, NEON_DATABASE_URL_DEV, NEON_DATABASE_URL,
# DATABASE_URL, else local docker postgres on 5433.
#
# Optional env:
#   YOUTUBE_LOCK_PATH=~/.cache/open-navigator/youtube.lock — shared advisory flock across YouTube crawlers (#4444)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

wants_help=0
for arg in "$@"; do
  case "$arg" in
    --) break ;;
    -h|--help) wants_help=1; break ;;
  esac
done

# Keep the caller's lock override before loading repository defaults.
requested_youtube_lock_path="${YOUTUBE_LOCK_PATH-}"
if [[ -f "${ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT}/.env"
  set +a
fi
YOUTUBE_LOCK_PATH="${requested_youtube_lock_path:-${YOUTUBE_LOCK_PATH:-}}"

# Shared advisory lock across YouTube crawlers (#4444), matching
# scrapers.youtube.continuous's default path (~/.cache/open-navigator/youtube.lock).
# Never unlink the lock file: unlinking breaks flock mutual exclusion.
acquire_youtube_lock() {
  local lock_path="${YOUTUBE_LOCK_PATH:-}"
  if [[ -z "$lock_path" ]]; then
    if [[ -z "${HOME:-}" ]]; then
      if [[ -n "${DRY_RUN:-}" ]]; then
        return 0
      fi
      echo "ERROR: HOME is unset and YOUTUBE_LOCK_PATH is not set; cannot determine youtube.lock path." >&2
      exit 1
    fi
    lock_path="$HOME/.cache/open-navigator/youtube.lock"
  fi
  if ! command -v flock >/dev/null 2>&1; then
    echo "WARN: flock not found; proceeding without shared YouTube lock ($lock_path)." >&2
    return 0
  fi
  mkdir -p "$(dirname "$lock_path")"
  # Open in append mode (never `>`) so a contending run does not truncate the
  # active holder's metadata before flock -n 9 fails.
  exec 9>>"$lock_path"
  if ! flock -n 9; then
    echo "ERROR: YouTube lock $lock_path is already held by another YouTube crawler; exiting (75)." >&2
    exit 75
  fi
  # Refresh holder metadata now that we hold the lock (matches continuous.py).
  if [[ -w "$lock_path" ]]; then
    : > "$lock_path" 2>/dev/null || true
    printf '{"pid":%d,"since":"%s","argv":"youtube_run_backfill_bronze_youtube_publish_dates.sh"}\n' \
      "$$" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&9 2>/dev/null || true
  fi
}

if (( wants_help == 0 )); then
  acquire_youtube_lock
fi

exec .venv/bin/python packages/scrapers/src/scrapers/youtube/backfill_bronze_youtube_publish_dates.py "$@"
