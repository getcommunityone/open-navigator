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

type DiscoverCounts = Parameters<typeof discoverSplit>[0]

/** True when the row carries the split (#4228): its parts add up to ``failed``. A report saved before it doesn't. */
function hasSplit(row: DiscoverCounts): boolean {
  return (row.searched_none ?? 0) + (row.not_searched ?? 0) + (row.needs_channel ?? 0) === row.failed
}

/**
 * The places Discover has searched (#5216): with a video or channel, searched with nothing found, or with a channel but
 * no recent meetings. The bar counts these, so a Filter whose every place is searched reaches 100% instead of stopping
 * at the places where a channel was found. A report saved before the split counts ``done`` only.
 */
export function discoverSearched(row: DiscoverCounts): number {
  if (!hasSplit(row)) return row.done
  return row.done + row.failed - (row.not_searched ?? 0)
}

/** Every place in the row is searched (#5216); never true for a report saved before the split, or an empty row. */
export function discoverAllSearched(row: DiscoverCounts & { total?: number }): boolean {
  const total = row.total ?? row.done + row.failed
  return total > 0 && hasSplit(row) && (row.not_searched ?? 0) === 0
}
