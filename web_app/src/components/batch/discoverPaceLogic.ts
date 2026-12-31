/**
 * Discover's pace and ETA on the Batch jobs page (#4593), the way the transcripts row shows one.
 * The API works out the numbers (api/batch_jobs/discover_eta.py): places searched in the last 24 hours (also when
 * today's YouTube searches are used up; only the note changes) and the ETA for the places not searched yet. This file
 * only words them. With no ETA it shows "—" and the API's reason, never a made-up time.
 */
import { fmtEta } from '../../lib/batchStagePace'

export type DiscoverEtaRow = {
  total?: number
  not_searched?: number
  site_checked?: number
  waiting_for_search?: number
  site_checked_24h?: number
  site_eta_hours?: number | null
  search_eta_hours?: number | null
  rate_per_hour?: number | null
  eta_hours?: number | null
  eta_basis?: string
  eta_note?: string
}

const n = (v: number) => v.toLocaleString('en-US')

/** A long ETA in plain words: minutes and hours as the other rows show them, then whole days, then "over a year". */
export function fmtEtaLong(hours: number | null | undefined): string {
  if (hours == null || !Number.isFinite(hours) || hours <= 0) return '—'
  if (hours < 48) return fmtEta(hours)
  const days = hours / 24
  if (days > 365) return 'over a year'
  return `${Math.round(days)} days`
}

/** Places searched per day, from the API's per-hour rate; null with no pace. */
export function placesPerDay(row: DiscoverEtaRow): number | null {
  const r = row.rate_per_hour
  if (r == null || !Number.isFinite(r) || r <= 0) return null
  return Math.round(r * 24)
}

/** The short pace on the row while Discover runs (#4593, #4686). */
export function discoverPaceLabel(row: DiscoverEtaRow): string | null {
  if (row.eta_basis === 'done') return null
  if (row.site_checked != null || row.waiting_for_search != null) {
    const waiting = row.waiting_for_search ?? 0
    const siteLeft = Math.max(0, (row.total ?? 0) - (row.site_checked ?? 0))
    const sitePart =
      siteLeft === 0
        ? 'free checks done'
        : `${n(siteLeft)} left for free checks${row.site_eta_hours != null ? ` (${fmtEtaLong(row.site_eta_hours)})` : ''}`
    const searchPart =
      waiting === 0
        ? '0 waiting for search'
        : `${n(waiting)} waiting for search${row.search_eta_hours != null ? ` (${fmtEtaLong(row.search_eta_hours)})` : ''}`
    return `${sitePart} · ${searchPart}`
  }
  const perDay = placesPerDay(row)
  if (perDay == null || row.eta_hours == null) return 'no ETA'
  return `${n(perDay)} searched a day · done in ${fmtEtaLong(row.eta_hours)}`
}

/** The ETA sentences in the expanded row (#4593, #4686). */
export function discoverEtaText(row: DiscoverEtaRow): {
  eta: string
  left: string
  note: string
  siteLine: string | null
  searchLine: string | null
} {
  const hasSplit = row.site_checked != null || row.waiting_for_search != null
  const siteLeft = Math.max(0, (row.total ?? 0) - (row.site_checked ?? 0))
  const siteLine = hasSplit
    ? `${n(row.site_checked ?? 0)}${row.total != null ? ` of ${n(row.total)}` : ''} free checks done${siteLeft > 0 && row.site_eta_hours != null ? ` (ETA ${fmtEtaLong(row.site_eta_hours)} for ${n(siteLeft)} left)` : ''}`
    : null
  const waiting = row.waiting_for_search ?? 0
  const searchLine = hasSplit
    ? `${n(waiting)} waiting for a YouTube search${waiting > 0 && row.search_eta_hours != null ? ` (ETA ${fmtEtaLong(row.search_eta_hours)})` : ''}`
    : null
  return {
    eta: row.eta_basis === 'done' ? 'done' : fmtEtaLong(row.eta_hours),
    left: `${n(row.not_searched ?? 0)} not searched yet`,
    note: row.eta_note ?? '',
    siteLine,
    searchLine,
  }
}

/** The latest of several ISO times, compared as times (not text); '' when none parses. */
export function latestIso(...isos: Array<string | null | undefined>): string {
  let best = ''
  let bestMs = -Infinity
  for (const iso of isos) {
    const ms = iso ? Date.parse(iso) : NaN
    if (Number.isFinite(ms) && ms > bestMs) {
      best = iso as string
      bestMs = ms
    }
  }
  return best
}

/** Tooltip for a stage's Last activity timestamp (#4593, #5893). */
export function stageActivityTitle(params: {
  running: boolean
  fromSaved?: boolean
  rowLastAt?: string | null
  activityIso?: string | null
}): string {
  if (params.running) return 'Last activity (stage is running)'
  if (params.fromSaved && params.rowLastAt && params.activityIso === params.rowLastAt) {
    return 'Last activity (from saved summary)'
  }
  return 'Last activity'
}
