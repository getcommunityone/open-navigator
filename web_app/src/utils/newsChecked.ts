/**
 * "News last checked Dec 30": when a place's own news sites were last read (`checked_at` on GET /api/news, #5673), in
 * the reader's time zone. The year shows only when it isn't this one. Null when the API gave no time, so nothing is said.
 */
export function newsCheckedLabel(checkedAt: string | null | undefined, now: Date = new Date()): string | null {
  if (!checkedAt) return null
  const d = new Date(checkedAt)
  if (Number.isNaN(d.getTime())) return null
  const year = d.getFullYear() === now.getFullYear() ? undefined : ('numeric' as const)
  return `News last checked ${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year })}`
}
