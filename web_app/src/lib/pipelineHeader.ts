/** How long a job may go without recorded progress before the page calls it stalled (the API uses the same hour). */
export const STALL_SECONDS = 3600

/**
 * Whether a batch row that says "running" has really stopped. Only numbers counted just now can say so: saved numbers
 * are as old as the last visit, and a job started outside the page is known to be alive (#4346).
 */
export function batchRowsStale(opts: {
  runningRows: number
  liveSteps: number
  fromSaved: boolean
  secondsSinceActivity: number | null
}): boolean {
  return (
    opts.runningRows > 0 &&
    opts.liveSteps === 0 &&
    !opts.fromSaved &&
    opts.secondsSinceActivity != null &&
    opts.secondsSinceActivity > STALL_SECONDS
  )
}
