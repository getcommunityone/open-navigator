// Which year a map's figures are really from (#5538). Towns and ZIP codes have figures for fewer years than states and
// counties, so the year the reader picked can be one we have nothing for. Then every place shows the same nearest year,
// and the page says which.
import { trendCell } from './censusMapValueMode'

/** The Census writes "not available" as a large negative number. */
const REAL_FIGURE = -1e7
export const isFigure = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v > REAL_FIGURE

/** The order to look for a year in: the one asked for, then older ones from the newest, then newer ones from the oldest. */
export function yearsToTry(years: readonly string[], asked: string): string[] {
  const others = [...new Set(years)].filter((y) => y !== asked).sort()
  return [asked, ...others.filter((y) => y < asked).reverse(), ...others.filter((y) => y > asked)]
}

/** The years a set of places has figures for. A year with fewer than half the places of the fullest year doesn't count: a
 *  handful of towns would stand for all of them. */
export function yearsWithFigures(byGeoid: Record<string, unknown> | null | undefined, slug: string): string[] {
  const counts: Record<string, number> = {}
  for (const row of Object.values(byGeoid ?? {})) {
    const series = (row as Record<string, unknown> | null)?.[slug]
    if (!series || typeof series !== 'object') continue
    for (const year of Object.keys(series)) if (isFigure(trendCell(series, year))) counts[year] = (counts[year] ?? 0) + 1
  }
  const fullest = Math.max(0, ...Object.values(counts))
  return Object.keys(counts).filter((y) => counts[y]! * 2 >= fullest).sort()
}

/** The held year to show for the year asked for, or null when none is held. */
export const nearestYear = (held: readonly string[], asked: string): string | null => yearsToTry(held, asked).find((y) => held.includes(y)) ?? null

/** Said under the map when the figures are from another year than the one picked. */
export function otherYearNote(what: string, shown: string, asked: string): string | null {
  return shown === asked ? null : `${what} figures are for ${shown}: we don’t have them for ${asked}.`
}
