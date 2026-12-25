/** Search by date (#4268): the range in the address, its presets, and its plain name. Days are YYYY-MM-DD, both ends included. */

export interface DayRange {
  from: string
  to: string
}

/** The result types that carry a date (`DATED_TYPES` in api/routes/search.py). The rest are left out while a range is set. */
export const DATED_TYPES: readonly string[] = ['decisions', 'meetings', 'documents', 'meeting_documents', 'bills', 'news', 'newsletters', 'events']

/** A real day, or ''. `2026-02-30` is not one. */
export function realDay(raw: string | null | undefined): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw ?? '')
  if (!m) return ''
  const d = new Date(`${raw}T00:00:00Z`)
  return Number(m[1]) >= 1000 && !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === raw ? raw! : ''
}

export function badRange({ from, to }: DayRange): boolean {
  return !!from && !!to && to < from
}

/** The range the address asks for, or null. One that can't be (an end before its start) counts as none. */
export function datesFromUrl(params: URLSearchParams): DayRange | null {
  const range = { from: realDay(params.get('date_from')), to: realDay(params.get('date_to')) }
  return (range.from || range.to) && !badRange(range) ? range : null
}

export type DatePreset = 'any' | 'month' | 'year' | 'custom'

/** A preset's days, worked out from the reader's own today and written into the address, so a copied link keeps them. */
export function presetRange(preset: 'month' | 'year', today: string): DayRange {
  if (preset === 'year') return { from: `${today.slice(0, 4)}-01-01`, to: `${today.slice(0, 4)}-12-31` }
  const d = new Date(`${today}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() - 30)
  return { from: d.toISOString().slice(0, 10), to: today }
}

export function presetOf(range: DayRange | null, today: string): DatePreset {
  if (!range) return 'any'
  const same = (p: 'month' | 'year') => {
    const r = presetRange(p, today)
    return r.from === range.from && r.to === range.to
  }
  return same('month') ? 'month' : same('year') ? 'year' : 'custom'
}

const dayName = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' })

/** "Jun 1, 2026 to Nov 30, 2026", "Since Jun 1, 2026" or "Up to Nov 30, 2026". Always the days, never "past 30 days", which a copied link would outlive. */
export function rangeLabel({ from, to }: DayRange): string {
  if (from && to) return from === to ? dayName(from) : `${dayName(from)} to ${dayName(to)}`
  return from ? `Since ${dayName(from)}` : `Up to ${dayName(to)}`
}
