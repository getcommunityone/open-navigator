import type { SpendRow } from '../../api/batchJobs'

/** Money for display: 2 decimals, 4 below $0.01; null (unknown) is an em dash, never $0. */
export function formatUsd(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const digits = v !== 0 && Math.abs(v) < 0.01 ? 4 : 2
  return `$${v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`
}

/** Rows whose usage_date falls in the last `days` UTC days (today counts as day 1). */
export function lastDaysRows(rows: SpendRow[], days: number, now: Date = new Date()): SpendRow[] {
  const cutoff = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - days + 1))
  const cut = cutoff.toISOString().slice(0, 10)
  return rows.filter((r) => r.usage_date >= cut)
}

/** Note for calls with no price, or null when there are none. */
export function unpricedNote(n: number): string | null {
  if (!n) return null
  return `${n.toLocaleString('en-US')} ${n === 1 ? 'call has' : 'calls have'} no price on file`
}
