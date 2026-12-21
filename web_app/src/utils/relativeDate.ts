/**
 * Format a meeting date or timestamp concisely for recent items:
 * - Full ISO timestamps within 24 hours: "Just now", "X min ago", "X hour(s) ago".
 * - Calendar dates (or older timestamps) within 13 days: "Today", "Yesterday", "X days ago".
 * - Older dates: "Dec 8, 2026".
 *
 * Never invents an hour offset for date-only strings ("YYYY-MM-DD").
 */
export function formatRelativeDate(input: string, now: Date = new Date()): string {
  const trimmed = input.trim()
  if (!trimmed) return ''

  const hasTime = /T\d{2}:\d{2}/.test(trimmed)
  if (hasTime) {
    const dt = new Date(trimmed)
    if (Number.isNaN(dt.getTime())) return trimmed
    const diffMs = now.getTime() - dt.getTime()
    if (diffMs >= 0 && diffMs < 86_400_000) {
      const mins = Math.floor(diffMs / 60_000)
      if (mins < 1) return 'Just now'
      if (mins < 60) return `${mins} min ago`
      const hrs = Math.floor(mins / 60)
      return `${hrs} ${hrs === 1 ? 'hour' : 'hours'} ago`
    }
    const dayDiff = dayDifferenceUtc(dt, now)
    if (dayDiff === 0) return 'Today'
    if (dayDiff === 1) return 'Yesterday'
    if (dayDiff >= 2 && dayDiff <= 13) return `${dayDiff} days ago`
    return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })
  }

  const m = trimmed.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!m) return trimmed
  const dt = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])))
  if (Number.isNaN(dt.getTime())) return trimmed

  const dayDiff = dayDifferenceUtc(dt, now)
  if (dayDiff === 0) return 'Today'
  if (dayDiff === 1) return 'Yesterday'
  if (dayDiff >= 2 && dayDiff <= 13) return `${dayDiff} days ago`
  return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })
}

function dayDifferenceUtc(target: Date, now: Date): number {
  const tUtc = Date.UTC(target.getUTCFullYear(), target.getUTCMonth(), target.getUTCDate())
  const nUtc = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())
  return Math.round((nUtc - tUtc) / 86_400_000)
}
