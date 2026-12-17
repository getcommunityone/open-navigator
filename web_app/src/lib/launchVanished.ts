/** A launch whose process is gone and left no exit status (#3414). */
export const LAUNCH_VANISHED_STOP =
  'Stopped: the process ended without an exit status'

export type LaunchStepView = {
  step: string
  state?: string
  ended_reason?: string
  last_line?: string
  last_at?: string
}

const VANISHED_SHOWN_MS = 3 * 24 * 3600 * 1000

/**
 * Steps the page must show as stopped, not as a quiet staleness counter. A run that ended more than 3 days ago is
 * old news and is left out (#4346); one with no readable time is kept.
 */
export function vanishedLaunchSteps(
  steps: LaunchStepView[] | undefined,
  now: number = Date.now(),
): LaunchStepView[] {
  return (steps ?? []).filter(
    (s) =>
      s.state === 'vanished' && !(now - Date.parse(s.last_at ?? '') > VANISHED_SHOWN_MS),
  )
}

/** Steps a live process is running that this page didn't start (#3902). */
export function outsideRunningSteps(
  steps: LaunchStepView[] | undefined,
  trackedSteps: Iterable<string>,
): LaunchStepView[] {
  const tracked = new Set(trackedSteps)
  return (steps ?? []).filter((s) => s.state === 'running' && !tracked.has(s.step))
}

/**
 * Whether the page has its own job to stop, which blocks the other Run buttons (#761). The API also reports busy for a
 * job started outside the page: that one blocks only its own step, and only its own Stop button ends it, not Stop all (#3902, #4228).
 */
export function pageJobsBusy(
  trackedSteps: number,
  apiBusy: boolean,
  outsideSteps: number,
): boolean {
  return trackedSteps > 0 || (apiBusy && outsideSteps === 0)
}

/** A log line without its time, level and module: "Done — wrote 5 new rows". */
export function plainLogLine(line: string | undefined): string {
  return (line ?? '')
    .replace(/^\d{4}-\d\d-\d\d[ T][\d:.]+\s*\|\s*\w+\s*\|\s*(?:\S+:\S+:\d+\s+-\s+)?/, '')
    .trim()
}
