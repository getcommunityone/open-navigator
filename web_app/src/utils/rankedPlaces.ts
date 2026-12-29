import type { CensusMetricRankDirection } from './censusDataDictionary'
import type { CensusValueMode } from './censusMapValueMode'

export interface RankedPlace {
  id: string
  name: string
  value: number
}

/** Which way a ranked list runs. It is the way the "#46 of 52" rank on the card runs, so the two always agree. */
export const lowestFirst = (direction: CensusMetricRankDirection) => direction === 'lower'

/** The one order for the list and the ranks: by figure, and places with the same figure by id. */
const inOrder = (direction: CensusMetricRankDirection) => (a: { id: string; value: number }, b: { id: string; value: number }) =>
  (lowestFirst(direction) ? a.value - b.value : b.value - a.value) || a.id.localeCompare(b.id)

const withFigures = (values: Record<string, number | null | undefined>) =>
  Object.entries(values).flatMap(([id, value]) => (typeof value === 'number' && Number.isFinite(value) ? [{ id, value }] : []))

/** Each place's "#46 of 52" for the card and the map's labels, in the same order as the list beside the map. */
export function ranksOf(values: Record<string, number | null | undefined>, direction: CensusMetricRankDirection): Record<string, { rank: number; total: number }> {
  const places = withFigures(values).sort(inOrder(direction))
  return Object.fromEntries(places.map((p, i) => [p.id, { rank: i + 1, total: places.length }]))
}

/** Places in rank order (#5538). A place with no figure is left out, never drawn as zero. */
export function rankedPlaces(
  values: Record<string, number | null | undefined>,
  nameOf: (id: string) => string | null | undefined,
  direction: CensusMetricRankDirection,
): RankedPlace[] {
  return withFigures(values)
    .sort(inOrder(direction))
    .flatMap(({ id, value }) => {
      const name = nameOf(id)
      return name ? [{ id, name, value }] : []
    })
}

/** What the map's numbers are, in the title and under the figure. */
export function measureWords(label: string, mode: CensusValueMode): string {
  if (mode === 'yoy') return `${label}, change from the year before`
  if (mode === 'vs_natl') return `${label}, compared with the average of the states`
  return label
}

/** The map's title: what the figures show when there are places to compare, else what the map is of. */
export function censusMapTitle({
  label,
  area = null,
  mode,
  year,
  places,
  where,
}: {
  label: string
  /** The state or county whose parts are drawn; none for the whole country. */
  area?: string | null
  mode: CensusValueMode
  year: string
  /** The areas drawn, in any order. Empty when this level has no list. */
  places: readonly RankedPlace[]
  /** Said when there is nothing to compare, for example "by ZIP code". */
  where: string
}): string {
  const what = `${measureWords(area ? `${label} in ${area}` : label, mode)}, ${year}`
  if (places.length < 2) return `${what}, ${where}`
  const values = places.map((p) => p.value)
  const high = Math.max(...values)
  const low = Math.min(...values)
  if (high === low) return `${what}: the same everywhere`
  const at = (v: number) => {
    const tied = places.filter((p) => p.value === v)
    return tied.length === 1 ? tied[0]!.name : `${tied.length} places`
  }
  return `${what}: highest in ${at(high)}, lowest in ${at(low)}`
}

/** The Census writes one dollar over a round figure for "that much or more": $250,001 is a median of $250,000 or more. */
const TOP_CODED: Record<string, number> = { median_household_income: 250_001, median_home_value: 2_000_001, median_gross_rent: 3_501 }

/** A dollar figure or a count in full ("$104,828"), so places that round to the same short figure can be told apart.
 *  Null for a figure that has its own short form (a percent, minutes, an index, a change). */
export function exactFigure(value: number, slug: string, format: string | undefined, mode: CensusValueMode): string | null {
  if (mode !== 'raw' || (format !== 'currency' && format !== 'count')) return null
  const top = TOP_CODED[slug] === value
  const whole = Math.round(Math.abs(top ? value - 1 : value)).toLocaleString('en-US')
  return `${value < 0 ? '-' : ''}${format === 'currency' ? '$' : ''}${whole}${top ? '+' : ''}`
}
