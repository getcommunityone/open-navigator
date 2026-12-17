/** The three plain counts behind the Find channels (Discover) row (#4228). They add up to the row's total. */
export function discoverSplit(row: {
  done: number
  failed: number
  searched_none?: number
  not_searched?: number
}): string {
  const n = (v: number) => v.toLocaleString('en-US')
  const found = `${n(row.done)} with a video or channel`
  // A report saved before the split existed has neither half: show only what it counted.
  if ((row.searched_none ?? 0) + (row.not_searched ?? 0) !== row.failed) return found
  return `${found} · ${n(row.searched_none ?? 0)} searched, nothing found · ${n(row.not_searched ?? 0)} not searched yet`
}
