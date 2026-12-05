import { describe, expect, it } from 'vitest'
import { US_WHOLE_LABEL, inUsWhole, rankShade, shareOfUsWhole, signedChange, statsOf, usWholeTotal } from './data'
import type { Metric, Row } from './types'

const metrics: Metric[] = [
  { slug: 'pov', label: 'Poverty rate', format: 'percent' },
  { slug: 'inc', label: 'Income', format: 'currency' },
]
const fmt = (_s: string, v: number | null) => (v == null ? '—' : String(v))
const row = (fips: string, v: number | null): Row => ({ fips, code: fips, name: fips, region: null, vals: { pov: v } })

describe('signedChange', () => {
  it('uses percentage points for percentage metrics and a signed number otherwise', () => {
    expect(signedChange('pov', 10, 23, metrics, fmt)).toBe('+13 pp')
    expect(signedChange('pov', 10, 8.5, metrics, fmt)).toBe('−1.5 pp')
    expect(signedChange('inc', 100, 70, metrics, fmt)).toBe('−30')
  })
  it('never computes a change from a missing value', () => {
    expect(signedChange('pov', null, 5, metrics, fmt)).toBe('—')
    expect(signedChange('pov', 5, undefined, metrics, fmt)).toBe('—')
  })
})

describe('rankShade', () => {
  it('shades the best rank 1 and the worst 0, flipping when lower is better', () => {
    const rows = [row('a', 1), row('b', 2), row('c', 3), row('d', null)]
    const hi = rankShade(rows, 'pov', false)
    expect([hi.get('a'), hi.get('b'), hi.get('c'), hi.get('d')]).toEqual([0, 0.5, 1, null])
    const lo = rankShade(rows, 'pov', true)
    expect([lo.get('a'), lo.get('c')]).toEqual([1, 0])
  })
})

describe('statsOf', () => {
  it('summarises only the geographies that have a value', () => {
    const s = statsOf([row('a', 1), row('b', 5), row('c', null)], 'pov')
    expect(s.n).toBe(2)
    expect(s.median).toBe(3)
    expect(s.high?.r.fips).toBe('b')
    expect(s.low?.r.fips).toBe('a')
    expect(statsOf([], 'pov').median).toBeNull()
  })
})

// #863: the Share section (02) and the Pivot Share column (03) take a share of the same whole: the 50 states and DC,
// the geographies ACS "United States" covers. Puerto Rico is outside it. Stand-in rows, not ACS figures.
describe('share of the U.S. total (#863)', () => {
  const geo = (fips: string, name: string, v: number | null): Row => ({ fips, code: fips, name, region: null, vals: { pop: v } })
  const ROWS: Row[] = [geo('01', 'Alabama', 300), geo('06', 'California', 600), geo('11', 'District of Columbia', 100), geo('72', 'Puerto Rico', 1000), geo('56', 'Wyoming', null)]

  it('the whole is the 50 states and DC: Puerto Rico and empty values are left out', () => {
    expect(inUsWhole({ fips: '72' })).toBe(false)
    expect(inUsWhole({ fips: '11' })).toBe(true)
    expect(usWholeTotal(ROWS, 'pop')).toBe(1000)
    expect(US_WHOLE_LABEL).toBe('U.S. total (50 states + DC)')
  })

  it('a state has one share, whichever section asks', () => {
    const total = usWholeTotal(ROWS, 'pop')!
    expect(shareOfUsWhole(ROWS[1]!, 'pop', total)).toBeCloseTo(60)
    // Before #863 the Pivot divided by every row (2000 here, with Puerto Rico), so California read 30 %.
    expect(shareOfUsWhole(ROWS[1]!, 'pop', total)).not.toBeCloseTo((600 / 2000) * 100)
  })

  it('Puerto Rico and a missing value have no share of the U.S. total', () => {
    const total = usWholeTotal(ROWS, 'pop')!
    expect(shareOfUsWhole(ROWS[3]!, 'pop', total)).toBeNull()
    expect(shareOfUsWhole(ROWS[4]!, 'pop', total)).toBeNull()
  })

  it('no whole when nothing in it has a value', () => {
    expect(usWholeTotal([geo('72', 'Puerto Rico', 5)], 'pop')).toBeNull()
    expect(usWholeTotal([], 'pop')).toBeNull()
  })
})
