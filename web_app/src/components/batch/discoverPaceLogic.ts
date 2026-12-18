/**
 * Discover's pace and ETA on the Batch jobs page (#4593), the way the transcripts row shows one.
 * The API works out the numbers (api/batch_jobs/discover_eta.py): places searched in the last 24 hours (also when
 * today's YouTube searches are used up; only the note changes) and the ETA for the places not searched yet. This file
 * only words them. With no ETA it shows "—" and the API's reason, never a made-up time.
 */
import { fmtEta } from '../../lib/batchStagePace'

export type DiscoverEtaRow = {
  not_searched?: number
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

/** The short pace on the row while Discover runs: "216 searched a day · done in over a year", or "no ETA". */
export function discoverPaceLabel(row: DiscoverEtaRow): string | null {
  if (row.eta_basis === 'done') return null
  const perDay = placesPerDay(row)
  if (perDay == null || row.eta_hours == null) return 'no ETA'
  return `${n(perDay)} searched a day · done in ${fmtEtaLong(row.eta_hours)}`
}

/** The ETA sentence in the expanded row: "ETA over a year for 84,415 not searched yet" plus the API's note. */
export function discoverEtaText(row: DiscoverEtaRow): { eta: string; left: string; note: string } {
  return {
    eta: row.eta_basis === 'done' ? 'done' : fmtEtaLong(row.eta_hours),
    left: `${n(row.not_searched ?? 0)} not searched yet`,
    note: row.eta_note ?? '',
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
