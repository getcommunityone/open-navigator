import { describe, expect, it } from 'vitest'
import { nationalFigure, officialNationalValue, sumOfStatesAndDc } from './censusNational'
import { nationalValueForSlug } from './dataExplorerScorecardHelpers'

// Test fixtures only (shaped like state_trends.json), never served.
const FIPS51 = Array.from({ length: 56 }, (_, i) => String(i + 1).padStart(2, '0')).filter(
  (f) => !['03', '07', '14', '43', '52'].includes(f),
)

describe('officialNationalValue', () => {
  it('reads the national block by string year and never fills a gap', () => {
    const trends = { national: { NAME: 'United States', median_household_income: { '2022': 75149 } } }
    expect(officialNationalValue(trends, '2022', 'median_household_income')).toBe(75149)
    expect(officialNationalValue(trends, '2023', 'median_household_income')).toBeNull()
    expect(officialNationalValue({}, '2022', 'median_household_income')).toBeNull()
  })
})

describe('sumOfStatesAndDc', () => {
  it('sums the 50 states and DC, leaving out Puerto Rico', () => {
    const rows = [...FIPS51.map((fips) => ({ fips, value: 1 })), { fips: '72', value: 1000 }]
    expect(FIPS51).toHaveLength(51)
    expect(sumOfStatesAndDc(rows)).toBe(51)
  })
  it('gives no total when a state is missing', () => {
    expect(sumOfStatesAndDc(FIPS51.slice(1).map((fips) => ({ fips, value: 1 })))).toBeNull()
  })
})

describe('nationalFigure', () => {
  const states = FIPS51.map((fips, i) => ({ fips, value: 100 + i }))
  it('uses the official figure for a median, not the middle state', () => {
    expect(nationalFigure('currency', 75149, states)).toEqual({ value: 75149, basis: 'official' })
  })
  it('keeps the summed value for a count', () => {
    expect(nationalFigure('count', 999, states)).toEqual({ value: states.reduce((a, s) => a + s.value, 0), basis: 'sum' })
  })
  it('falls back to the middle value only without an official figure', () => {
    expect(nationalFigure('currency', null, states).basis).toBe('middle')
    expect(nationalFigure('currency', null, [])).toEqual({ value: null, basis: 'none' })
  })
})

describe('nationalValueForSlug', () => {
  const trends = {
    by_state: {
      '01': { total_population: { '2022': 5_000_000 }, median_household_income: { '2022': 59_000 } },
      '06': { total_population: { '2022': 39_000_000 }, median_household_income: { '2022': 92_000 } },
    },
    national: { NAME: 'United States', median_household_income: { '2022': 75_149 } },
  }
  const manifest = { metrics: [{ slug: 'median_household_income', format: 'currency' }, { slug: 'total_population', format: 'count' }] }
  it('prefers the official national median over the population-weighted composite', () => {
    expect(nationalValueForSlug(trends, manifest, '2022', 'median_household_income')).toBe(75_149)
  })
  it('keeps the composite when the export has no national row', () => {
    const { national: _n, ...noNat } = trends
    void _n
    const v = nationalValueForSlug(noNat, manifest, '2022', 'median_household_income')
    expect(v).toBeCloseTo((59_000 * 5 + 92_000 * 39) / 44, 0)
  })
})
