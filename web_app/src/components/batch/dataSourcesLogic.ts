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
