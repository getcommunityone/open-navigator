import { apiTyped } from '../lib/apiClient'
import { authHeaders } from '../lib/authHeader'
import { tracedFetch } from '../lib/api'

export type BatchJobsTotals = {
  batches: number
  running: number
  states: number
  states_planned: number
  states_started: number
  states_completed: number
  processed_jurisdictions: number
  failed_jurisdictions: number
  remaining_jurisdictions: number
  videos_ok: number
  videos_fail: number
  videos_attempted: number
  files_transcripts: number
  files_transcripts_disk: number
  transcript_hours: number
  bronze_download_rows: number
  files_analysis: number
  files_reports: number
  /** Analyses summarised in the last 24h (file mtime within the rolling window). */
  files_analysis_recent?: number
  /** Reports generated in the last 24h (file mtime within the rolling window). */
  files_reports_recent?: number
  /** Analysis errors stamped in the last 24h (bronze policy_analysis_error). */
  files_analysis_errors_recent?: number
  /** Report errors stamped in the last 24h (bronze policy_report_error). */
  files_reports_errors_recent?: number
  /** Most recent transcript-download stamp (all time, ISO) — "Last transcript" ago card. */
  last_transcript_at?: string
  /** Most recent analysis stamp (all time, ISO) — drives the "Last analysis" ago card. */
  last_analysis_at?: string
  /** Most recent report stamp (all time, ISO) — drives the "Last report" ago card. */
  last_report_at?: string
}

export type BatchVideoResult = {
  video_id: string
  title: string
  status: string
  error: string
  transcript_source: string
  finished_at: string
  duration_seconds?: number | null
}

export type BatchJurisdictionRun = {
  state_code: string
  jurisdiction_id: string
  jurisdiction_name: string
  status: string
  started_at: string
  updated_at?: string
  finished_at: string
  elapsed_seconds: number
  exit_code: number
  stats: Record<string, number>
  videos: BatchVideoResult[]
  file_counts: Record<string, number>
  current_video_id?: string
  current_video_title?: string
  current_video_started_at?: string
}

export type BatchJob = {
  batch_id: string
  step: string
  status: string
  started_at: string
  updated_at: string
  finished_at: string
  config: Record<string, unknown>
  summary: Record<string, unknown>
  jurisdictions: BatchJurisdictionRun[]
}

export type PipelineStage =
  | 'discover'
  | 'videos'
  | 'transcripts'
  // Meetings we know the speakers of, from any source (#3493, #5706). Count only, no step.
  | 'transcripts_diarized'
  | 'analyses_light'
  | 'reports_light'
  | 'analyses_full'
  | 'reports_full'
  // Legacy aliases (pre-#755) — still accepted if an older API payload arrives.
  | 'analyses'
  | 'reports'

export const FULL_FILTER_OPTIONS = [
  { key: 'has_decisions', label: 'Has decisions', defaultChecked: true },
  { key: 'interestingness', label: 'High interestingness', defaultChecked: true },
  { key: 'data_center', label: 'Data-center mention', defaultChecked: false },
] as const

export type FullFilterKey = (typeof FULL_FILTER_OPTIONS)[number]['key']

/** Per-entity split of a stage (discover: counties vs municipalities). Sums to the row. */
export type StageBreakdownEntry = {
  entity: string
  done: number
  total: number
  failed: number
}

/** One place the speaker labels come from (#5706). Counts only, never a name. */
export type SpeakerSource = {
  key: string
  label: string
  done: number
  /** The meetings this source could cover. */
  total: number
  added_24h?: number
  last_at?: string
  /** `nightly`, or `one_run` for a source that ran once and isn't scheduled. */
  schedule?: string
}

/** One (scope, stage) row. ``scope`` is a 2-letter state code or ``ALL`` (rollup). */
export type StageReportRow = {
  scope: string
  stage: PipelineStage | string
  done: number
  total: number
  failed: number
  /** Discover only (#4228): failed = searched_none + not_searched + needs_channel (#5149). */
  searched_none?: number
  not_searched?: number
  /** A channel on file but no recent meetings: Discover skips it (#5149). */
  needs_channel?: number
  /** Discover only (#4593): places searched in the last 24 hours and since midnight Pacific, and the ETA for
   * not_searched built from them. eta_hours is null when there is no pace to go on; eta_note says why. */
  searched_24h?: number
  /** Discover only: jurisdictions checked in last 24h that have a YouTube channel URL. */
  discover_found_24h?: number
  /** Real rolling-24h additions (videos, transcripts) returned on the ALL rollup row. */
  added_24h?: number
  /** Discover only (#4686): free website/handle checks done, places waiting only for a search, and their ETAs. */
  site_checked?: number
  waiting_for_search?: number
  site_checked_24h?: number
  site_eta_hours?: number | null
  search_eta_hours?: number | null
  searched_today?: number
  rate_per_hour?: number | null
  eta_hours?: number | null
  eta_basis?: string
  eta_note?: string
  last_at: string
  /** Optional split (#3005): discover by entity (counties, municipalities, openpublica places); transcripts by
   * source (youtube, localview, openpublica, internet_archive); analyses_light by reading (jev, lite). */
  breakdown?: StageBreakdownEntry[]
  /** Speaker step only (#5706): one line per place its labels come from. */
  sources?: SpeakerSource[]
}

export type StageTiming = {
  avg_seconds?: number | null
  last_path?: string
  last_at?: string
}

export type StageReport = {
  states: string[]
  rows: StageReportRow[]
  /** Per-stage cadence + last file: keyed by stage name. */
  timing?: Record<string, StageTiming>
}

export type LaunchLog = {
  step: string
  path: string
  lines: string[]
  /** Best-effort "current item" line parsed from the log tail. */
  current: string
  current_since: string
  /** Operator blocker from the log tail (billing / VPN) (#699). */
  blocker?: string | null
  /** False when this log's run has ended, so the page says "Not running" above it (#3967). */
  is_live?: boolean
  /** When the run started (ISO), from the log's name. */
  started_at?: string | null
  /** Exit code from the `.exit` file beside the log; null while running or when the run left none. */
  exit_code?: number | null
  /** Plain reason the run ended ("finished", "exit 127"); empty while live. */
  ended_reason?: string
}

export async function fetchLaunchLog(step: string): Promise<LaunchLog> {
  const r = await tracedFetch(
    `/api/batch-jobs/launch/log?step=${encodeURIComponent(step)}&lines=150`,
    { headers: authHeaders(), signal: AbortSignal.timeout(10_000) },
  )
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as LaunchLog
}

export type BatchJobsDashboardPayload = {
  generated_at: string
  /** Latest batch/jurisdiction progress timestamp (not API build time). */
  last_activity_at?: string
  totals: BatchJobsTotals
  batches: BatchJob[]
  /** Long-format per-state pipeline coverage (scope×stage rows). */
  stage_report?: StageReport
  source?: 'database' | 'files'
  /** ``summary`` = metrics only; ``full`` = all per-video rows included. */
  detail?: 'summary' | 'full' | string
  /** True for the copy saved before the API restarted, while new counts run (#3903). */
  from_saved?: boolean
  /** With from_saved: the last try at new counts failed. */
  update_failed?: boolean
}

export type LaunchStepState = 'running' | 'exited' | 'vanished'

/** One step on GET /api/batch-jobs/launch (#3414). */
export type LaunchStepStatus = {
  step: string
  state: LaunchStepState
  ended_reason?: string
  last_line?: string
  last_at?: string
  /** What to know about a running step, in plain words (#4228). */
  note?: string
  /** Discover while running (#4593), from its log tail: median seconds per place and the last place finished. */
  seconds_per_place?: number | null
  last_place?: string
  last_place_at?: string
}

export type LaunchStatus = {
  enabled: boolean
  busy: boolean
  running: number
  /** Steps currently running — different steps can run concurrently. */
  running_steps: string[]
  /** Live but stalled (>1h no activity) — re-launchable. */
  stalled_steps: string[]
  /** Per step: running, a numeric exit, or vanished (pid gone, no exit status). */
  launch_steps?: LaunchStepStatus[]
  steps: string[]
  /** Operator warning when a live launch is inactive, VPN down, or billing exhausted. */
  warning?: string
  /** True when the newest launch log mentions Surfshark / VPN required. */
  vpn_down?: boolean
  /** True when launch log shows Gemini 402 prepaid credits depleted (#699). */
  billing_exhausted?: boolean
  /** Seconds since the most inactive live launch last progressed (log/DB). */
  inactive_seconds?: number | null
  /** Steps the watchdog re-spawned on this poll (#752). */
  resumed_steps?: string[]
  /** Human note for auto-resume / waiting-for-VPN (#752). */
  auto_resume_note?: string
}

export type LaunchResult = {
  launched: boolean
  pid?: number | null
  step: string
  states: string[]
  log: string
  detail: string
}

/** How long the Run buttons wait for the launch check: it took 20 to 40 s on a busy machine, and a 10 s cut-off hid them (#4514). */
export const LAUNCH_STATUS_TIMEOUT_MS = 60_000

export async function fetchLaunchStatus(): Promise<LaunchStatus> {
  const r = await tracedFetch('/api/batch-jobs/launch', {
    signal: AbortSignal.timeout(LAUNCH_STATUS_TIMEOUT_MS),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as LaunchStatus
}

export async function launchPipeline(body: {
  step: string
  states?: string[]
  n?: number
  parallel?: number
  cohort?: BatchCohort
  full_filters?: string[]
  /** Last N days (1–365); omit for no limit. Still capped at `n` per place. */
  days?: number
}): Promise<LaunchResult> {
  const r = await tracedFetch('/api/batch-jobs/launch', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) {
    let detail = `HTTP ${r.status}`
    try {
      const j = (await r.json()) as { error?: string; detail?: string }
      if (j?.error || j?.detail) detail = (j.error || j.detail) as string
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  return (await r.json()) as LaunchResult
}

export type LaunchPreview = {
  jurisdictions: number
  videos: number
  by_state: { state_code: string; jurisdictions: number; videos: number }[]
}

/** How many places and videos a launch would cover (read-only count, #2988). */
export async function fetchLaunchPreview(params: {
  step: string
  cohort: BatchCohort
  states?: string[]
  n: number
  days?: number
}): Promise<LaunchPreview> {
  const q = new URLSearchParams({
    step: params.step,
    cohort: params.cohort,
    n: String(params.n),
  })
  if (params.states?.length) q.set('states', params.states.join(','))
  if (params.days) q.set('days', String(params.days))
  const r = await tracedFetch(`/api/batch-jobs/launch-preview?${q}`, {
    headers: authHeaders(),
    signal: AbortSignal.timeout(60_000),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as LaunchPreview
}

export type StopResult = {
  stopped: number
  steps: string[]
  pids: number[]
  detail: string
}

/** Stop running pipeline launch(es). Omit `step` to stop everything. */
export async function stopPipeline(body: {
  step?: string
  force?: boolean
} = {}): Promise<StopResult> {
  const r = await tracedFetch('/api/batch-jobs/launch/stop', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) {
    let detail = `HTTP ${r.status}`
    try {
      const j = (await r.json()) as { error?: string; detail?: string }
      if (j?.error || j?.detail) detail = (j.error || j.detail) as string
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  return (await r.json()) as StopResult
}

// #5051: large_cities = cities of 100,000+ people (Tuscaloosa's size or larger), the default Filter for now.
export type BatchCohort = 'large_cities' | 'priority' | 'data_centers' | 'all'

export type CohortsResponse = {
  large_cities: string[]
  priority: string[]
  data_centers: string[]
  all: string[]
}

export async function fetchCohorts(): Promise<CohortsResponse> {
  const r = await tracedFetch('/api/batch-jobs/cohorts', {
    headers: authHeaders(),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as CohortsResponse
}

export type BatchJobsDetailLevel = 'summary' | 'standard' | 'full'

type ApiErrorBody = { detail?: string | { msg?: string }[] }

/** User-visible message from failed ``api.get`` (includes FastAPI ``detail``). */
export function batchJobsFetchErrorMessage(error: unknown): string {
  const err = error as {
    message?: string
    response?: { data?: ApiErrorBody; status?: number; statusText?: string }
  }
  const detail = err.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }
  if (Array.isArray(detail)) {
    const text = detail.map((d) => d?.msg).filter(Boolean).join('; ')
    if (text) return text
  }
  if (err.response?.status) {
    return `HTTP ${err.response.status}: ${err.response.statusText ?? 'Error'}`
  }
  return err.message ?? 'unknown error'
}

export async function fetchBatchJobsDashboard(
  refreshFiles = false,
  detail: BatchJobsDetailLevel = 'summary',
  cohort?: BatchCohort,
): Promise<BatchJobsDashboardPayload> {
  const query = new URLSearchParams({
    refresh_files: String(refreshFiles),
    enrich_bronze: 'false',
    detail,
    batch_limit: '25',
  })
  if (cohort) query.set('cohort', cohort)
  const r = await tracedFetch(`/api/batch-jobs/?${query}`, {
    headers: authHeaders(),
    signal: AbortSignal.timeout(30_000),
  })
  if (!r.ok) {
    let detailMsg = `HTTP ${r.status}`
    try {
      const j = (await r.json()) as { detail?: string }
      if (j?.detail) detailMsg = j.detail
    } catch {
      /* ignore */
    }
    throw new Error(detailMsg)
  }
  const data = (await r.json()) as BatchJobsDashboardPayload
  if (data == null) {
    // openapi-fetch resolved with neither data nor error — e.g. an empty body
    // or a 30s-aborted request. Returning undefined here makes React Query emit
    // a cryptic "data is undefined" error; throw a real message instead.
    throw new Error(
      'Batch jobs API returned an empty response (the API may be down, restarting, or slow — try restarting it and reloading).',
    )
  }
  return data
}

// ---- Why did videos fail? (#792) -------------------------------------------------

/** Every stage with a failed badge (#1553). Only the caption stages offer a retry (the API refuses the others). */
export type FailureStage = 'videos' | 'transcripts' | 'analyses_light' | 'reports_light' | 'analyses_full' | 'reports_full'

export type RetryHow = 'caption_retry' | 'rerun_cli' | 'restamp_cli' | ''

/** What the page says for a group that is retryable but not from the Retry button (#1574). */
export function retryHowLabel(how: RetryHow | undefined): string {
  if (how === 'rerun_cli') return 'Retryable: re-queue from the CLI (billed re-run)'
  if (how === 'restamp_cli') return 'Fixed in code: restamp from the CLI (free)'
  return ''
}

export type FailureReasonGroup = {
  key: string
  label: string
  advice: string
  /** True when trying again can work; false for no captions, private or removed videos. */
  retryable: boolean
  /** How (#1574): 'caption_retry' (the Retry button), 'rerun_cli' (billed re-run, re-queued from the CLI),
   *  'restamp_cli' (fixed in code, free restamp from the CLI), or '' when nothing can be retried. */
  retry_how?: RetryHow
  count: number
  reasons: Array<{
    reason: string
    /** Short id for this reason (md5 of the normalized text); the videos request uses it. */
    reason_id: string
    count: number
    example: string
    /** A video that failed with this reason, for a link to watch it. */
    example_video_id: string | null
  }>
}

export type FailureReasonsPayload = {
  stage: string
  cohort: string
  state: string
  total: number
  truncated: boolean
  groups: FailureReasonGroup[]
}

export type FailureRowsPayload = {
  stage: string
  reason_id: string
  total: number
  rows: Array<{
    video_id: string
    title: string
    jurisdiction_id: string
    jurisdiction_name: string
    state_code: string
    error: string
  }>
}

async function getJson<T>(path: string, query: URLSearchParams): Promise<T> {
  const r = await tracedFetch(`${path}?${query}`, {
    headers: authHeaders(),
    signal: AbortSignal.timeout(60_000),
  })
  if (!r.ok) {
    let detailMsg = `HTTP ${r.status}`
    try {
      const j = (await r.json()) as { detail?: string }
      if (j?.detail) detailMsg = j.detail
    } catch {
      /* ignore */
    }
    throw new Error(detailMsg)
  }
  return (await r.json()) as T
}

export function fetchFailureReasons(
  stage: FailureStage,
  cohort: string,
  state: string,
): Promise<FailureReasonsPayload> {
  const q = new URLSearchParams({ stage, cohort })
  if (state) q.set('state', state)
  return getJson<FailureReasonsPayload>('/api/batch-jobs/failure-reasons', q)
}

export function fetchFailureRows(
  stage: FailureStage,
  cohort: string,
  state: string,
  reasonId: string,
  offset: number,
  limit = 50,
): Promise<FailureRowsPayload> {
  const q = new URLSearchParams({
    stage,
    cohort,
    reason_id: reasonId,
    offset: String(offset),
    limit: String(limit),
  })
  if (state) q.set('state', state)
  return getJson<FailureRowsPayload>('/api/batch-jobs/failures', q)
}

export type RetryFailuresResult = {
  stage: string
  group: string
  reason_id: string
  dry_run: boolean
  /** Failed videos in the chosen group or reason. */
  matched: number
  /** Videos that were waiting out the 30-day cooldown and are now due. */
  made_due: number
  /** Videos with no cooldown: the next Backfill already picks them up. */
  already_due: number
}

/** Make the failed videos of a retryable group (or one reason) due for the next caption Backfill.
 *  Deletes nothing. ``dry_run`` only counts. */
export async function retryFailures(body: {
  stage: FailureStage
  cohort: string
  state: string
  group?: string
  reason_id?: string
  dry_run: boolean
}): Promise<RetryFailuresResult> {
  const r = await tracedFetch('/api/batch-jobs/failures/retry', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ ...body, state: body.state || null }),
    signal: AbortSignal.timeout(60_000),
  })
  if (!r.ok) {
    let detailMsg = `HTTP ${r.status}`
    try {
      const j = (await r.json()) as { detail?: string }
      if (j?.detail) detailMsg = j.detail
    } catch {
      /* ignore */
    }
    throw new Error(detailMsg)
  }
  return (await r.json()) as RetryFailuresResult
}

export type FailedVideosListPayload = {
  rows: Array<{
    batch_id: string
    batch_step: string
    state_code: string
    jurisdiction_id: string
    jurisdiction_name: string
    video: BatchVideoResult
  }>
  total_fail_in_summaries: number
  truncated: boolean
}

export async function fetchFailedVideos(
  batchId?: string,
  limit = 500,
): Promise<FailedVideosListPayload> {
  const { data, error } = await apiTyped.GET('/api/batch-jobs/failed-videos', {
    params: {
      query: { ...(batchId ? { batch_id: batchId } : {}), limit },
    },
    signal: AbortSignal.timeout(60_000),
  })
  if (error) throw error
  return data as FailedVideosListPayload
}

export async function fetchBatchJurisdictions(
  batchId: string,
  stateCode: string,
): Promise<BatchJurisdictionRun[]> {
  const { data, error } = await apiTyped.GET(
    '/api/batch-jobs/{batch_id}/jurisdictions',
    { params: { path: { batch_id: batchId }, query: { state: stateCode.toUpperCase() } } },
  )
  if (error) throw error
  return (data.jurisdictions ?? []) as BatchJurisdictionRun[]
}

export async function fetchBatchJobDetail(
  batchId: string,
  includeVideos: 'all' | 'failed_only' | 'none' | 'running' = 'all',
): Promise<BatchJob> {
  const { data, error } = await apiTyped.GET('/api/batch-jobs/{batch_id}', {
    params: {
      path: { batch_id: batchId },
      query: { enrich_bronze: false, include_videos: includeVideos },
    },
  })
  if (error) throw error
  return data as BatchJob
}

/** Attach on-demand jurisdiction rows to a summary-only batch row. */
export function mergeBatchJurisdictions(
  batch: BatchJob,
  jurisdictions: BatchJurisdictionRun[],
): BatchJob {
  return { ...batch, jurisdictions }
}

/** Merge jurisdiction rows (and videos) from a detail fetch into cached dashboard data. */
export function mergeBatchIntoDashboard(
  prev: BatchJobsDashboardPayload | undefined,
  batch: BatchJob,
): BatchJobsDashboardPayload | undefined {
  if (!prev) return prev
  const batches = prev.batches.map((b) =>
    b.batch_id === batch.batch_id ? { ...b, ...batch, jurisdictions: batch.jurisdictions } : b,
  )
  if (!batches.some((b) => b.batch_id === batch.batch_id)) {
    batches.unshift(batch)
  }
  return { ...prev, batches, detail: 'full' }
}

/** SSE URL for live dashboard updates (Postgres-backed). */
export function batchJobsStreamUrl(cohort?: BatchCohort): string {
  const base = import.meta.env.PROD
    ? '/api'
    : import.meta.env.VITE_API_URL || '/api'
  const prefix = base.endsWith('/') ? base.slice(0, -1) : base
  const q = cohort ? `?cohort=${encodeURIComponent(cohort)}` : ''
  return `${prefix}/batch-jobs/stream${q}`
}

/** One server-sent event: its `event:` name (default "message") and its joined `data:` lines. */
export type SseEvent = { event: string; data: string }

/**
 * Split buffered SSE text into complete events (blank-line separated) and the unfinished tail.
 * Comment lines (":") and fields other than event/data are ignored.
 */
export function parseSseBuffer(buffer: string): { events: SseEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n?/g, '\n')
  const blocks = normalized.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events: SseEvent[] = []
  for (const block of blocks) {
    let event = 'message'
    const data: string[] = []
    for (const line of block.split('\n')) {
      if (!line || line.startsWith(':')) continue
      const colon = line.indexOf(':')
      const field = colon === -1 ? line : line.slice(0, colon)
      let value = colon === -1 ? '' : line.slice(colon + 1)
      if (value.startsWith(' ')) value = value.slice(1)
      if (field === 'event') event = value
      else if (field === 'data') data.push(value)
    }
    if (data.length > 0) events.push({ event, data: data.join('\n') })
  }
  return { events, rest }
}

export type BatchJobsStreamHandlers = {
  onOpen?: () => void
  onSummary: (payload: BatchJobsDashboardPayload) => void
  /** The stream failed, was refused (401/403) or ended; the caller falls back to polling. */
  onError: () => void
}

/**
 * Live dashboard updates from GET /api/batch-jobs/stream, read with fetch so the admin bearer token is sent
 * (#3539: the stream is admin-only, and EventSource can't set an Authorization header). Returns a stop function.
 */
export function openBatchJobsStream(
  cohort: BatchCohort | undefined,
  handlers: BatchJobsStreamHandlers,
): () => void {
  const controller = new AbortController()
  let stopped = false
  const fail = () => {
    if (!stopped) handlers.onError()
  }
  void (async () => {
    try {
      const r = await fetch(batchJobsStreamUrl(cohort), {
        headers: authHeaders({ Accept: 'text/event-stream' }),
        signal: controller.signal,
      })
      if (!r.ok || !r.body) {
        fail()
        return
      }
      if (!stopped) handlers.onOpen?.()
      const reader = r.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      for (;;) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const parsed = parseSseBuffer(buffer)
        buffer = parsed.rest
        for (const ev of parsed.events) {
          if (stopped || ev.event !== 'summary') continue
          try {
            handlers.onSummary(JSON.parse(ev.data) as BatchJobsDashboardPayload)
          } catch {
            /* ignore a malformed event */
          }
        }
      }
      fail()
    } catch {
      fail()
    }
  })()
  return () => {
    stopped = true
    controller.abort()
  }
}

// #800: the grid of failed items for every stage.
export type FailureGridStage =
  | 'videos'
  | 'transcripts'
  | 'analyses_light'
  | 'reports_light'
  | 'analyses_full'
  | 'reports_full'

export type FailureGridRow = {
  video_id: string
  title: string
  jurisdiction_id: string
  jurisdiction_name: string
  state_code: string
  channel_id: string
  channel_url: string
  event_date: string
  meeting_type: string
  error: string
  group: string
  group_label: string
  advice: string
  retryable: boolean
  retry_how?: RetryHow
  last_updated: string
  event_id: string
}

export type FailureGridPayload = {
  stage: string
  cohort: string
  state: string
  error_column: string
  where_to_look: string
  total: number
  columns: { key: string; label: string; sortable: boolean }[]
  rows: FailureGridRow[]
}

export function fetchFailureGrid(opts: {
  stage: FailureGridStage
  cohort: string
  state: string
  q: string
  group: string
  sort: string
  dir: 'asc' | 'desc'
  limit: number
  offset: number
}): Promise<FailureGridPayload> {
  const q = new URLSearchParams({
    stage: opts.stage,
    cohort: opts.cohort,
    sort: opts.sort,
    dir: opts.dir,
    limit: String(opts.limit),
    offset: String(opts.offset),
  })
  if (opts.state) q.set('state', opts.state)
  if (opts.q) q.set('q', opts.q)
  if (opts.group) q.set('group', opts.group)
  return getJson<FailureGridPayload>('/api/batch-jobs/failure-grid', q)
}

// #1623: refresh public data sources from the batch-jobs page.
export type DataSourceRow = {
  key: string
  label: string
  cost_class: 'free' | 'needs_vpn' | 'needs_key' | 'billed' | string
  docs_url: string
  bronze_tables: string[]
  rows: Record<string, number | null>
  /** #4089: newest load date in each table (YYYY-MM-DD); null when the table is missing or doesn't record one. */
  loaded?: Record<string, string | null>
  /** #4089: false for a source that is only listed: no Preview or Refresh. */
  refreshable?: boolean
  last_refresh_at: string | null
  last_state: string | null
  running: boolean
  blocked_reason: string | null
  /** #2183: openstates_monthly only — the dump month of the OpenStates copy in use; null when unknown. */
  dump_month?: string | null
  /** #2183: the registry schedule ('monthly_first') or null, and whether SOURCES_SCHEDULE_ENABLED turns it on. */
  schedule?: string | null
  schedule_enabled?: boolean
}
export type DataSourcesPayload = { sources: DataSourceRow[]; disk_free_gb: number | null; launch_enabled: boolean; pending?: boolean }
export type RefreshResult = { job_id: string | null; dry_run: boolean; commands: string[][]; started: boolean }

export function fetchDataSources(): Promise<DataSourcesPayload> {
  return getJson<DataSourcesPayload>('/api/batch-jobs/sources', new URLSearchParams())
}

export async function refreshDataSource(key: string, dryRun: boolean): Promise<RefreshResult> {
  const r = await tracedFetch(`/api/batch-jobs/sources/${encodeURIComponent(key)}/refresh?dry_run=${dryRun}`, {
    method: 'POST',
    headers: authHeaders(),
  })
  const body = await r.json()
  if (!r.ok) throw new Error((body as { detail?: string }).detail || `HTTP ${r.status}`)
  return body as RefreshResult
}

// #1592: jurisdictions Discover hasn't found a YouTube channel for (the Discover failed badge).
export type DiscoverMissStatus =
  | 'never_searched'
  | 'candidates_unaccepted'
  | 'site_error'
  | 'searched_no_match'

/** The four government types Discover counts (#3072, #3947), in the order the page shows them. */
export const DISCOVER_MISS_ENTITIES = [
  'counties',
  'cities',
  'townships',
  'school_districts',
  'special_districts',
] as const

export type DiscoverMissEntity = (typeof DISCOVER_MISS_ENTITIES)[number]

/** Older links say `municipalities`; that is the cities type (#3947). Unknown values read as no filter. */
export function normalizeDiscoverMissEntity(value: string | null | undefined): DiscoverMissEntity | '' {
  const v = (value || '').trim().toLowerCase()
  const e = v === 'municipalities' ? 'cities' : v
  return (DISCOVER_MISS_ENTITIES as readonly string[]).includes(e) ? (e as DiscoverMissEntity) : ''
}

export type DiscoverMissRow = {
  jurisdiction_id: string
  geoid: string
  state_code: string
  name: string
  entity: DiscoverMissEntity | string
  website_url: string
  status: DiscoverMissStatus | string
  last_checked_at: string
  discovered_at: string
  candidate_count: number
  checks_count: number
  last_error: string
}

export type DiscoverMissesPayload = {
  cohort: string
  state: string
  total: number
  status_counts: Record<string, number>
  status_labels: Record<string, string>
  entity_counts: Record<string, number>
  rows: DiscoverMissRow[]
}

export function fetchDiscoverMisses(opts: {
  cohort: string
  state: string
  entity: string
  status: string
  q: string
  sort: string
  dir: 'asc' | 'desc'
  limit: number
  offset: number
}): Promise<DiscoverMissesPayload> {
  const q = new URLSearchParams({
    cohort: opts.cohort,
    sort: opts.sort,
    dir: opts.dir,
    limit: String(opts.limit),
    offset: String(opts.offset),
  })
  if (opts.state) q.set('state', opts.state)
  if (opts.entity) q.set('entity', opts.entity)
  if (opts.status) q.set('status', opts.status)
  if (opts.q) q.set('q', opts.q)
  return getJson<DiscoverMissesPayload>('/api/batch-jobs/discover-misses', q)
}

/** Spend over a window (#2073). cost_usd sums priced calls only; null when none were priced. */
export type SpendTotal = {
  /** What was billed: 0 on a free-tier key, null when unknown. */
  cost_usd: number | null
  call_count: number
  /** Calls that worked but have no price on file. */
  unpriced_call_count: number
  failed_call_count: number
  /** The total by how it was paid (#4088). Free-tier calls cost 0, so they aren't here. */
  split: { credit_usd: number; paid_usd: number; unrecorded_usd: number }
}

/** How calls were paid; null when nobody has recorded it. */
export type PaidWith = 'free_tier' | 'credit' | 'paid'

export type SpendRow = {
  /** ISO date string (UTC day). */
  usage_date: string
  stage: string
  model: string
  api_mode: string
  paid_with: PaidWith | null
  call_count: number
  /** What was billed: 0 on a free-tier key, null when no price applies. */
  cost_usd: number | null
  unpriced_call_count: number
  failed_call_count: number
}

export type SpendResponse = {
  /** When the usage logs were last loaded (newest call time), ISO, or null. */
  as_of: string | null
  totals: { today: SpendTotal; last_7d: SpendTotal; last_30d: SpendTotal }
  rows: SpendRow[]
}

export async function fetchSpend(days = 30): Promise<SpendResponse> {
  const r = await tracedFetch(`/api/batch-jobs/spend?days=${encodeURIComponent(String(days))}`, {
    headers: authHeaders(),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as SpendResponse
}

/** One budget line this month (#3031): a model (or "jev-" for every Jev version) against its monthly limit. */
export type BudgetLine = {
  model: string
  call_count: number
  /** Calls with no sourced price: not counted in spent_usd. */
  unpriced_call_count: number
  spent_usd: number
  /** null when the line has no limit of its own. */
  limit_usd: number | null
}

/** Spend against the budget the batch jobs' guard checks before a paid call (#3031). */
export type BudgetResponse = {
  /** UTC month, "YYYY-MM". */
  month: string
  /** UTC day, "YYYY-MM-DD". */
  day: string
  /** 0 (the default) means paid jobs refuse to start. */
  daily_limit_usd: number
  daily_spent_usd: number
  /** Every paid job is refused (the daily or monthly total is reached). */
  paid_jobs_blocked: boolean
  /** Limits reached: "daily", "monthly", or "monthly <model>" (that model's jobs only). */
  blocked_by: string[]
  lines: BudgetLine[]
  total: BudgetLine
}

export async function fetchLlmBudget(): Promise<BudgetResponse> {
  const r = await tracedFetch('/api/batch-jobs/llm-budget', {
    headers: authHeaders(),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as BudgetResponse
}

/** Counts and cost of the meeting-places job (#5463). Costs are null when no price is on file. */
export type MeetingPlacesStatus = {
  meetings_read: number
  meetings_read_24h: number
  places: number
  places_with_tract: number
  private_homes: number
  cost_usd: number | null
  cost_24h_usd: number | null
  batches_waiting: number
}

export async function fetchMeetingPlaces(): Promise<MeetingPlacesStatus> {
  const r = await tracedFetch('/api/batch-jobs/meeting-places', {
    headers: authHeaders(),
    signal: AbortSignal.timeout(15_000),
  })
  if (!r.ok) throw new Error(`HTTP ${r.status}`)
  return (await r.json()) as MeetingPlacesStatus
}
