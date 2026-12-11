/**
 * #2610: the quote a national map tile shows. A state's tiles, counted west to east (`tileIndex` of `tileCount`), are divided
 * into as many contiguous runs as the state has quotes, so moving across the state moves through its quotes, a small move
 * keeps the recording playing, and the same tile always shows the same quote. A state with one quote keeps it.
 */
export function quoteForTile<T>(quotes: readonly T[], tileIndex: number, tileCount: number): T | undefined {
  const n = quotes.length
  if (n === 0) return undefined
  return quotes[quoteRun(n, tileIndex, tileCount)]
}

/** Which of `n` quotes a tile gets (its run), 0-based; 0 for a state with one quote or one tile. */
export function quoteRun(n: number, tileIndex: number, tileCount: number): number {
  if (n <= 1 || tileCount <= 1) return 0
  const i = Math.min(tileCount - 1, Math.max(0, Math.floor(tileIndex)))
  return Math.min(n - 1, Math.floor((i * n) / tileCount))
}

/**
 * #3057: whether moving from one tile to another stays on the same card: the same state and the same quote run. Then nothing
 * the card shows changes, so the map need not re-render its 2,240 boxes for the move.
 */
export function sameQuoteRun(n: number, a: { code: string | null; rank: number }, b: { code: string | null; rank: number; stateCount: number }): boolean {
  return a.code === b.code && quoteRun(n, a.rank, b.stateCount) === quoteRun(n, b.rank, b.stateCount)
}

/** #3057: how well a quote says who spoke: 0 a name ("First L." as served), 1 a role only, 2 neither. */
export function speakerRank(q: { speakerName?: string | null; role?: string | null }): 0 | 1 | 2 {
  if ((q.speakerName ?? '').trim()) return 0
  return (q.role ?? '').trim() ? 1 : 2
}

/** #3057: a state's quotes with a named speaker first, then a role only, then the rest; the served order is kept within each group. */
export function preferSpoken<T extends { speakerName?: string | null; role?: string | null }>(quotes: readonly T[]): readonly T[] {
  if (quotes.length < 2 || quotes.every((q) => speakerRank(q) === 2)) return quotes
  return quotes.map((q, i) => ({ q, i })).sort((a, b) => speakerRank(a.q) - speakerRank(b.q) || a.i - b.i).map((x) => x.q)
}
