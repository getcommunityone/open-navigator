/**
 * What the batch-jobs Run column shows while the launch status is unknown (#3695).
 *
 * The Run/Backfill/Stop buttons need `GET /api/batch-jobs/launch`. Before it has
 * answered once, or when it has never answered, the column says so in plain words
 * instead of going blank. Once one poll has answered, a later failed poll keeps
 * the last known buttons (React Query keeps `data` on error).
 */
export type LaunchGate = 'ready' | 'checking' | 'failed'

export function launchGate(opts: {
  hasData: boolean
  isError: boolean
}): LaunchGate {
  if (opts.hasData) return 'ready'
  return opts.isError ? 'failed' : 'checking'
}

export const LAUNCH_GATE_TEXT: Record<Exclude<LaunchGate, 'ready'>, string> = {
  checking: 'Checking whether jobs can run…',
  failed: "Couldn't check whether jobs can run.",
}
