import type { DataSourceRow } from '../../api/batchJobs'

/** Whether Refresh is clickable, and the reason shown when it is not (server reason first). */
export function refreshState(s: Pick<DataSourceRow, 'blocked_reason' | 'running'>): { disabled: boolean; reason: string | null } {
  if (s.blocked_reason) return { disabled: true, reason: s.blocked_reason }
  if (s.running) return { disabled: true, reason: 'refresh running' }
  return { disabled: false, reason: null }
}

/** A row count from the API, or an em dash when the table is missing. Never estimated. */
export function formatCount(n: number | null | undefined): string {
  return n == null ? '—' : n.toLocaleString()
}

/** #2183: "Dump 2026-12" for the OpenStates monthly source; null when the month isn't known (never a guess). */
export function dumpMonthLabel(month: string | null | undefined): string | null {
  return month && /^\d{4}-\d{2}$/.test(month) ? `Dump ${month}` : null
}

const SCHEDULE_TEXT: Record<string, string> = { monthly_first: 'Monthly on the 1st' }

/** #2183: "Monthly on the 1st · on" / "· off" for a source with a schedule; null when it has none. */
export function scheduleLabel(schedule: string | null | undefined, enabled: boolean | undefined): string | null {
  if (!schedule) return null
  return `${SCHEDULE_TEXT[schedule] ?? schedule} · ${enabled ? 'on' : 'off'}`
}
