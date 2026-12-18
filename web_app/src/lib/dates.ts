// Calendar dates (#4422). A meeting, bill action or version date is a day on the calendar, not a moment in time.
// `new Date('2026-05-18')` reads a date-only string as midnight UTC, which is still 17 May in every US time zone, so a
// meeting held on the 18th showed as 5/17. These helpers read the day itself and format it in the reader's locale.

const DAY = /^(\d{4})-(\d{2})-(\d{2})/

/** The local calendar day of a `YYYY-MM-DD` value (or the date part of an ISO date-time); null when it isn't one. */
export function parseDateOnly(value: string | null | undefined): Date | null {
  const m = value ? DAY.exec(value.trim()) : null
  if (!m) return null
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  return Number.isNaN(d.getTime()) ? null : d
}

/**
 * "5/18/2026" (or the locale's form) for a calendar date, never a day early. A value in another form ("May 18, 2026") is
 * read as the browser reads it, which has no UTC shift; null when it isn't a date at all.
 */
export function formatDateOnly(value: string | null | undefined, opts?: Intl.DateTimeFormatOptions): string | null {
  const d = parseDateOnly(value) ?? (value && !Number.isNaN(new Date(value).getTime()) ? new Date(value) : null)
  return d ? d.toLocaleDateString(undefined, opts) : null
}
