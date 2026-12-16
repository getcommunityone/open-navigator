/**
 * The plain line above a step's launch log on Admin → Batch jobs (#3967).
 *
 * The page tails the step's newest `launch_<step>_*.log` whether or not that run is alive. Without a line saying so, a
 * log from a run that failed hours ago reads as the live job's log. This turns the API's `is_live`, `started_at`,
 * `exit_code` and `ended_reason` into one sentence, or null when the log is live (it then looks as it always did).
 */

export type LaunchLogLiveness = {
  path?: string
  is_live?: boolean
  started_at?: string | null
  exit_code?: number | null
  ended_reason?: string
}

export type LaunchLogNotice = {
  /** `elsewhere`: a job the page didn't start is writing this step's files. `ended`: nothing is running. */
  kind: 'ended' | 'elsewhere'
  text: string
}

/** Files written this recently count as a job running now. */
export const ELSEWHERE_ACTIVE_MS = 10 * 60 * 1000

function sameDay(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
}

/** "today 8:03 am", "yesterday 5:16 pm", "Dec 12, 8:03 am". */
export function formatRunStart(iso: string | null | undefined, now: Date): string | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  const time = d
    .toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
    .replace(/\s?AM$/i, ' am')
    .replace(/\s?PM$/i, ' pm')
  if (sameDay(d, now)) return `today ${time}`
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  if (sameDay(d, yesterday)) return `yesterday ${time}`
  return `${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}, ${time}`
}

/** "finished", "failed (exit 127)", "stopped by the owner", "ended without an exit status". */
export function describeRunEnd(log: LaunchLogLiveness): string {
  const reason = (log.ended_reason ?? '').trim()
  if (log.exit_code === 0) return 'finished'
  if (reason === 'stopped by the owner') return reason
  if (log.exit_code != null) return `failed (exit ${log.exit_code})`
  if (reason === 'process ended without an exit status' || !reason) return 'ended without an exit status'
  return reason
}

/**
 * The notice for one step's log, or null when there is nothing to say (no log yet, or the log's run is live).
 *
 * `lastFileAt` is the step's newest output file time from the dashboard. When the log's own run has ended but files
 * are still landing, a job started elsewhere (a terminal, a rebuild script) is running, and the old log isn't its log.
 */
export function launchLogNotice(
  log: LaunchLogLiveness | null | undefined,
  opts: { lastFileAt?: string | null; now?: Date } = {},
): LaunchLogNotice | null {
  if (!log || !log.path) return null
  if (log.is_live !== false) return null
  const now = opts.now ?? new Date()
  const start = formatRunStart(log.started_at, now)
  const last = start ? `${start}, ${describeRunEnd(log)}` : describeRunEnd(log)
  const fileMs = opts.lastFileAt ? Date.parse(opts.lastFileAt) : NaN
  const filesLanding = Number.isFinite(fileMs) && now.getTime() - fileMs <= ELSEWHERE_ACTIVE_MS
  if (filesLanding) {
    return {
      kind: 'elsewhere',
      text: `A job started elsewhere is running this step. The log below is from an earlier run: ${last}.`,
    }
  }
  return { kind: 'ended', text: `Not running. Last run: ${last}.` }
}
