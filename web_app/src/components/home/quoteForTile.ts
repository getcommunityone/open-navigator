/**
 * #2610: the quote a national map tile shows. A state's tiles, counted west to east (`tileIndex` of `tileCount`), are divided
 * into as many contiguous runs as the state has quotes, so moving across the state moves through its quotes, a small move
 * keeps the recording playing, and the same tile always shows the same quote. A state with one quote keeps it.
 */
export function quoteForTile<T>(quotes: readonly T[], tileIndex: number, tileCount: number): T | undefined {
  const n = quotes.length
  if (n === 0) return undefined
  if (n === 1 || tileCount <= 1) return quotes[0]
  const i = Math.min(tileCount - 1, Math.max(0, Math.floor(tileIndex)))
  return quotes[Math.min(n - 1, Math.floor((i * n) / tileCount))]
}
