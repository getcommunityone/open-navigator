export interface BadgeDateParts {
  iso: string
  month: string
  day: string
  weekday: string
  /** "Wednesday, December 16, 2026". */
  full: string
}

/** The parts a date badge shows, or null for a missing or impossible date. Everything is read in UTC. */
export function badgeDateParts(date: string | null | undefined): BadgeDateParts | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:$|T| )/.exec((date ?? '').trim())
  if (!m) return null
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])]
  const dt = new Date(Date.UTC(y, mo - 1, d))
  // "2026-02-30" would roll over into March.
  if (dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return null
  const fmt = (o: Intl.DateTimeFormatOptions) => dt.toLocaleDateString('en-US', { ...o, timeZone: 'UTC' })
  return {
    iso: `${m[1]}-${m[2]}-${m[3]}`,
    month: fmt({ month: 'short' }),
    day: String(d),
    weekday: fmt({ weekday: 'short' }),
    full: fmt({ weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }),
  }
}
