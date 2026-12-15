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

/** Steps the page must show as stopped, not as a quiet staleness counter. */
export function vanishedLaunchSteps(
  steps: LaunchStepView[] | undefined,
): LaunchStepView[] {
  return (steps ?? []).filter((s) => s.state === 'vanished')
}
