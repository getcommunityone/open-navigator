#!/usr/bin/env bash
# Full pipeline: catalog → caption backfill → Gemini analyze → dbt rebuild
# for Seattle, Boston, Atlanta, and San Francisco.
#
# Usage (repo root):
#   ./packages/scrapers/scripts/youtube_run_launch_cities_all.sh
#   LOG=/tmp/my-run.log ./packages/scrapers/scripts/youtube_run_launch_cities_all.sh
#
# Optional env:
#   COOKIES=youtube_cookies.txt
#   MAX_VIDEOS=150          — per channel catalog cap
#   BACKFILL_LIMIT=40       — transcripts per city backfill pass
#   BACKFILL_DELAY=12       — seconds between caption fetches
#   ANALYZE_DAYS=90         — only analyze videos published in this window
#   SKIP_LOAD=1             — skip catalog refresh (backfill + analyze only)
#   SKIP_DBT=1              — skip final dbt rebuild
#   YOUTUBE_LOCK_PATH=~/.cache/open-navigator/youtube.lock — shared advisory flock across YouTube crawlers (#4444)

set -uo pipefail

usage() {
  echo "Usage: $0" >&2
  echo "  Full pipeline: catalog -> caption backfill -> Gemini analyze -> dbt rebuild" >&2
  echo "  for Seattle, Boston, Atlanta, and San Francisco." >&2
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
    printf '{"pid":%d,"since":"%s","argv":"youtube_run_launch_cities_all.sh"}\n' \
      "$$" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >&9 2>/dev/null || true
  fi
}

acquire_youtube_lock

source .venv/bin/activate

COOKIES="${COOKIES:-youtube_cookies.txt}"
MAX_VIDEOS="${MAX_VIDEOS:-150}"
BACKFILL_LIMIT="${BACKFILL_LIMIT:-40}"
BACKFILL_DELAY="${BACKFILL_DELAY:-12}"
ANALYZE_DAYS="${ANALYZE_DAYS:-90}"
LOG="${LOG:-/tmp/launch-cities-all_$(date +%Y%m%d_%H%M%S).log}"
PSQL_URL="${OPEN_NAVIGATOR_DATABASE_URL:-${NEON_DATABASE_URL_DEV:-${DATABASE_URL:-}}}"
if [[ -z "$PSQL_URL" ]]; then
  echo "ERROR: Set OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV before running." >&2
  exit 1
fi

exec > >(exec 9>&-; tee -a "$LOG") 2>&1
echo "=== launch-cities ALL $(date -Iseconds) log=$LOG ==="

run_load() {
  local jid="$1" name="$2" state="$3" channel="$4"
  echo "--- catalog $name ($jid) channel=$channel ---"
  python -m scrapers.youtube.load_youtube_for_jurisdiction \
    --jurisdiction-id "$jid" \
    --jurisdiction-name "$name" \
    --state "$state" \
    --channel-id "$channel" \
    --max-videos "$MAX_VIDEOS" \
    --days "${DAYS:-0}" \
    --skip-transcripts \
    --force || echo "WARN: catalog failed $name $channel"
}

run_backfill() {
  local jid="$1" name="$2"
  echo "--- backfill transcripts $name ($jid) limit=$BACKFILL_LIMIT delay=${BACKFILL_DELAY}s ---"
  python -m scrapers.youtube.backfill_jurisdiction_transcripts \
    --jurisdiction-id "$jid" \
    --cookies "$COOKIES" \
    --delay "$BACKFILL_DELAY" \
    --limit "$BACKFILL_LIMIT" \
    --order-by published_at || echo "WARN: backfill failed $name"
}

fix_transcript_flags() {
  local jid="$1"
  psql "$PSQL_URL" -q -c "
    UPDATE bronze.bronze_event_youtube_transcript t
    SET has_transcript = true
    FROM bronze.bronze_event_youtube y
    WHERE y.video_id = t.video_id
      AND y.jurisdiction_id = '$jid'
      AND coalesce(t.has_transcript, false) = false
      AND length(coalesce(t.raw_text, '')) > 100;
  " || true
}

run_analyze() {
  local jid="$1" state="$2"
  fix_transcript_flags "$jid"
  echo "--- analyze last ${ANALYZE_DAYS}d $jid ---"
  local count=0
  while IFS= read -r vid; do
    [[ -z "$vid" ]] && continue
    count=$((count + 1))
    echo "=== analyze [$count] $jid $vid $(date -Iseconds) ==="
    python -m llm.gemini.meeting_transcript_policy \
      --video-id "$vid" \
      --jurisdiction-id "$jid" \
      --state "$state" \
      --use-local-transcript \
      --run-part-2 \
      --persist-bronze || echo "FAILED analyze $vid"
  done < <(
    psql "$PSQL_URL" -tA -c "
      SELECT y.video_id
      FROM bronze.bronze_event_youtube y
      JOIN bronze.bronze_event_youtube_transcript t ON t.video_id = y.video_id
        AND (t.has_transcript OR length(coalesce(t.raw_text, '')) > 100)
      LEFT JOIN bronze.bronze_events_analysis_ai a
        ON a.structured_analysis->>'video_id' = y.video_id
        AND NOT (a.structured_analysis ? '_error')
      WHERE y.jurisdiction_id = '$jid'
        AND COALESCE(y.published_at, y.event_date::timestamp, y.loaded_at)
            >= NOW() - INTERVAL '${ANALYZE_DAYS} days'
        AND a.id IS NULL
      ORDER BY COALESCE(y.published_at, y.event_date::timestamp, y.loaded_at) DESC;
    "
  )
  if (( count == 0 )); then
    echo "No videos to analyze for $jid"
  fi
}

run_city() {
  local jid="$1" name="$2" state="$3"
  shift 3
  local -a channels=("$@")
  if [[ -z "${SKIP_LOAD:-}" ]]; then
    if ((${#channels[@]})); then
      local ch
      for ch in "${channels[@]}"; do
        run_load "$jid" "$name" "$state" "$ch"
      done
    fi
  fi
  run_backfill "$jid" "$name"
  run_analyze "$jid" "$state"
}

# Seattle — Seattle Channel (official; @cityofseattle / UCMFAKdxL6sATpkRqLdJyKUg are 404)
run_city seattle_5363000 Seattle WA UCu2IUja1ASnGIr_ORrtLReg

# Boston — multiple official channels
run_city boston_2507000 Boston MA \
  UCiMB3gH6PLe-JMDhxX4ZsmA \
  UCImopNmmU11qfuWBbiXdowQ \
  UCHsQucHjLMXpJo2Z8WYwJyg \
  UCRdMSsbwr4-n02KUd65oRDA

run_city atlanta_1304000 Atlanta GA UCMdVz77sRLkqJe5NLVB7uTQ

run_city san_francisco_0667000 "San Francisco" CA UCLKkoNhtPapzj5DiH4W3Q4w

if [[ -z "${SKIP_DBT:-}" ]]; then
  echo "--- final dbt rebuild ---"
  ./scripts/dbt.sh run --select bronze_meetings_from_ai+ event_meeting+ meeting_browse event_meeting_document \
    || echo "WARN: dbt rebuild failed"
fi

echo "=== DONE launch-cities ALL $(date -Iseconds) log=$LOG ==="
