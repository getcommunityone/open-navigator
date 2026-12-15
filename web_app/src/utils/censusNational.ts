/**
 * The published United States figure in `state_trends.json` (#2267).
 *
 * The Census map export writes `national: { NAME: "United States", <slug>: { "<year>": number } }`, read from the
 * Census `for=us:1` response. A median, the Gini index or a mean travel time can't be built from state figures, so
 * readers use this block for them. A count is still the sum of the states and DC.
 */

export type NationalTrendsBlock = { NAME?: string; [slug: string]: unknown }

/** 50 states and DC: the areas whose sum is the U.S. total (territories such as Puerto Rico, 72, are not in it). */
export function isStateOrDcFips(fips: string): boolean {
  const n = Number.parseInt(fips, 10)
  return Number.isFinite(n) && n >= 1 && n <= 56
}

/** The official national value for `slug` in vintage `vy`, or `null` when the export has none (never filled in). */
export function officialNationalValue(
  trends: { national?: NationalTrendsBlock | null } | null | undefined,
  vy: string,
  slug: string,
): number | null {
  const series = trends?.national?.[slug]
  if (series == null || typeof series !== 'object' || Array.isArray(series)) return null
  const v = (series as Record<string, unknown>)[vy]
  return typeof v === 'number' && Number.isFinite(v) ? v : null
}

/** Sum of a count over the states and DC; `null` unless every one of the 51 has a value (a partial sum is not a total). */
export function sumOfStatesAndDc(values: Array<{ fips: string; value: number | null | undefined }>): number | null {
  const byFips = new Map<string, number>()
  for (const { fips, value } of values) {
    const k = fips.padStart(2, '0')
    if (!isStateOrDcFips(k)) continue
    if (typeof value !== 'number' || !Number.isFinite(value)) return null
    byFips.set(k, value)
  }
  if (byFips.size !== 51) return null
  let total = 0
  for (const v of byFips.values()) total += v
  return total
}

export type NationalFigure = { value: number | null; basis: 'official' | 'sum' | 'middle' | 'none' }

/**
 * The single national figure a reader is shown for a metric: the official U.S. value for medians and rates, the sum of
 * the states and DC for counts, and only when neither exists the middle value across the areas (labelled as such).
 */
export function nationalFigure(
  format: string | undefined,
  official: number | null,
  states: Array<{ fips: string; value: number | null | undefined }>,
): NationalFigure {
  if (format === 'count') {
    const sum = sumOfStatesAndDc(states)
    if (sum != null) return { value: sum, basis: 'sum' }
    if (official != null) return { value: official, basis: 'official' }
  } else if (official != null) {
    return { value: official, basis: 'official' }
  }
  const vals = states
    .map((s) => s.value)
    .filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
    .sort((a, b) => a - b)
  if (!vals.length) return { value: null, basis: 'none' }
  return { value: vals[Math.floor(vals.length / 2)]!, basis: 'middle' }
}
