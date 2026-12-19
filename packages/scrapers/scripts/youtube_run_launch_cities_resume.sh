#!/usr/bin/env bash
# Resume launch-cities pipeline from Seattle analyze onward (after catalog + captions).
#
# Optional env:
#   YOUTUBE_LOCK_PATH=~/.cache/open-navigator/youtube.lock — shared advisory flock across YouTube crawlers (#4444)
set -euo pipefail

usage() {
  echo "Usage: $0" >&2
  echo "  Resume launch-cities pipeline from Seattle analyze onward (after catalog + captions)." >&2
}

case "${1:-}" in
  -h|--help)
    usage
    exit 0
    ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"

# Keep the caller's lock override explicit (matching youtube_run_priority_states_last_n.sh).
YOUTUBE_LOCK_PATH="${YOUTUBE_LOCK_PATH:-}"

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
    printf '{"pid":%d,"since":"%s","argv":"youtube_run_launch_cities_resume.sh"}\n' \
      "$$" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&9 2>/dev/null || true
  fi
}

acquire_youtube_lock

source .venv/bin/activate

COOKIES="${COOKIES:-youtube_cookies.txt}"
LOG="${LOG:-/tmp/launch-cities-resume.log}"
exec > >(exec 9>&-; tee -a "$LOG") 2>&1

echo "=== launch-cities RESUME $(date -Iseconds) ==="

run_load() {
  local jid="$1" name="$2" state="$3" channel="$4"
  echo "--- load_youtube $name ($jid) channel=$channel ---"
  python -m scrapers.youtube.load_youtube_for_jurisdiction \
    --jurisdiction-id "$jid" \
    --jurisdiction-name "$name" \
    --state "$state" \
    --channel-id "$channel" \
    --max-videos 150 \
    --days 0 \
    --cookies "$COOKIES" \
    --transcript-delay 6 \
    --force || echo "WARN: load failed $name $channel"
}

run_backfill() {
  local jid="$1" name="$2"
  echo "--- backfill transcripts $name ($jid) ---"
  python -m scrapers.youtube.backfill_jurisdiction_transcripts \
    --jurisdiction-id "$jid" \
    --cookies "$COOKIES" \
    --delay 6 \
    --limit 40 \
    --order-by published_at || echo "WARN: backfill failed $name"
}

run_analyze_14d() {
  local jid="$1" state="$2"
  echo "--- analyze last 14d $jid ---"
  local vids
  local db_url="${OPEN_NAVIGATOR_DATABASE_URL:-${NEON_DATABASE_URL_DEV:-${DATABASE_URL:-}}}"
  if [[ -z "$db_url" ]]; then
    echo "ERROR: Set OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV before running." >&2
    return 1
  fi
  vids=$(psql "$db_url" -tA -c "
    SELECT y.video_id
    FROM bronze.bronze_event_youtube y
    JOIN bronze.bronze_event_youtube_transcript t ON t.video_id = y.video_id AND t.has_transcript
    LEFT JOIN bronze.bronze_events_analysis_ai a
      ON a.structured_analysis->>'video_id' = y.video_id
      AND NOT (a.structured_analysis ? '_error')
    WHERE y.jurisdiction_id = '$jid'
      AND COALESCE(y.published_at, y.event_date::timestamp, y.loaded_at) >= NOW() - INTERVAL '14 days'
      AND a.id IS NULL
    ORDER BY COALESCE(y.published_at, y.event_date::timestamp, y.loaded_at) DESC;
  ")
  if [[ -z "${vids// /}" ]]; then
    echo "No videos to analyze for $jid"
    return 0
  fi
  for vid in $vids; do
    echo "=== analyze $jid $vid $(date -Iseconds) ==="
    python -m llm.gemini.meeting_transcript_policy \
      --video-id "$vid" \
      --jurisdiction-id "$jid" \
      --state "$state" \
      --use-local-transcript \
      --run-part-2 \
      --persist-bronze || echo "FAILED analyze $vid"
  done
}

# Seattle: catalog + captions already done 2026-06-22
run_analyze_14d seattle_5363000 WA

for ch in UCiMB3gH6PLe-JMDhxX4ZsmA UCImopNmmU11qfuWBbiXdowQ UCHsQucHjLMXpJo2Z8WYwJyg UCRdMSsbwr4-n02KUd65oRDA; do
  run_load boston_2507000 Boston MA "$ch"
done
run_backfill boston_2507000 Boston
run_analyze_14d boston_2507000 MA

run_load atlanta_1304000 Atlanta GA UCMdVz77sRLkqJe5NLVB7uTQ
run_backfill atlanta_1304000 Atlanta
run_analyze_14d atlanta_1304000 GA

run_load san_francisco_0667000 "San Francisco" CA UCLKkoNhtPapzj5DiH4W3Q4w
run_backfill san_francisco_0667000 "San Francisco"
run_analyze_14d san_francisco_0667000 CA

echo "--- final dbt rebuild ---"
./scripts/dbt.sh run --select bronze_meetings_from_ai+ event_meeting+ meeting_browse event_meeting_document

echo "=== DONE launch-cities RESUME $(date -Iseconds) ==="
