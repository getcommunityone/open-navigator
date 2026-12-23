/** The plain counts behind the Find channels (Discover) row (#4228). They add up to the row's total. */
export function discoverSplit(row: {
  done: number
  failed: number
  searched_none?: number
  not_searched?: number
  needs_channel?: number
}): string {
  const n = (v: number) => v.toLocaleString('en-US')
  const found = `${n(row.done)} with a video or channel`
  const needs = row.needs_channel ?? 0
  // A report saved before the split existed has neither half: show only what it counted.
  if ((row.searched_none ?? 0) + (row.not_searched ?? 0) + needs !== row.failed) return found
  const old = needs > 0 ? ` · ${n(needs)} with a channel but no recent meetings` : ''
  return `${found} · ${n(row.searched_none ?? 0)} searched, nothing found · ${n(row.not_searched ?? 0)} not searched yet${old}`
}
