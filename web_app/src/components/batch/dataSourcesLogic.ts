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

/** #4089: "Dec 11, 2026" from the API's calendar date. Read as a local date, so it never slips a day by time zone. */
export function formatLoadDate(iso: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso ?? '')
  if (!m) return '—'
  return new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

/** #4089: one line per table, in the same order as the row counts, with a tooltip naming the table. A table we could read
 *  that has no load date says so; an em dash is a table we have no values for (yet). */
export function loadDateLines(s: Pick<DataSourceRow, 'rows' | 'loaded'>): { table: string; text: string; title: string }[] {
  return Object.keys(s.rows).map((table) => {
    const date = s.loaded?.[table]
    const text = !date && s.rows[table] != null ? 'Not recorded' : formatLoadDate(date)
    return { table, text, title: date ? `${table}: newest row loaded ${date}` : `${table}: no load date known` }
  })
}

/** #4089: poll while a refresh runs or the API is still reading changed tables. */
export function pollInterval(d: { sources?: Pick<DataSourceRow, 'running'>[]; pending?: boolean } | undefined): number | false {
  return d?.pending || d?.sources?.some((s) => s.running) ? 15_000 : false
}
