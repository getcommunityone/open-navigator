import { describe, expect, it } from 'vitest'
import { censusMapTitle, exactFigure, lowestFirst, measureWords, rankedPlaces, ranksOf } from './rankedPlaces'

// Test fixtures only: small made-up figures, never served.
const names: Record<string, string> = { a: 'Adams', b: 'Baker', c: 'Clay', d: 'Dale' }
const nameOf = (id: string) => names[id]

describe('rankedPlaces (#5538)', () => {
  it('lists the highest first when more is ranked first, and the lowest first when less is', () => {
    const values = { a: 1, b: 3, c: 2 }
    expect(rankedPlaces(values, nameOf, 'higher').map((p) => p.id)).toEqual(['b', 'c', 'a'])
    expect(rankedPlaces(values, nameOf, 'lower').map((p) => p.id)).toEqual(['a', 'c', 'b'])
    expect(lowestFirst('lower')).toBe(true)
    expect(lowestFirst('higher')).toBe(false)
  })

  it('leaves out a place with no figure instead of drawing it as zero, and keeps a real zero', () => {
    expect(rankedPlaces({ a: null, b: undefined, c: Number.NaN, d: 0 }, nameOf, 'higher')).toEqual([{ id: 'd', name: 'Dale', value: 0 }])
  })

  it('leaves out a figure whose place has no name', () => {
    expect(rankedPlaces({ zz: 5, a: 1 }, nameOf, 'higher').map((p) => p.id)).toEqual(['a'])
  })

  it('gives the ranks in the order of the list, ties included, whichever way it runs', () => {
    const values = { d: 2, c: 2, a: 5, b: 2 }
    for (const direction of ['higher', 'lower'] as const) {
      const ranks = ranksOf(values, direction)
      expect(rankedPlaces(values, nameOf, direction).map((p) => ranks[p.id])).toEqual([1, 2, 3, 4].map((rank) => ({ rank, total: 4 })))
    }
  })

  it('counts only the places that have a figure', () => {
    expect(ranksOf({ a: 1, b: null, c: 3 }, 'higher')).toEqual({ c: { rank: 1, total: 2 }, a: { rank: 2, total: 2 } })
  })
})

describe('censusMapTitle (#5538)', () => {
  const title = (places: { id: string; name: string; value: number }[], mode: 'raw' | 'yoy' | 'vs_natl' = 'raw') =>
    censusMapTitle({ label: 'Median age', mode, year: '2024', places, where: 'by ZIP code' })

  it('names the highest and the lowest place, whatever order they come in', () => {
    const places = rankedPlaces({ a: 30, b: 50, c: 40 }, nameOf, 'lower')
    expect(title(places)).toBe('Median age, 2024: highest in Baker, lowest in Adams')
    expect(title([...places].reverse())).toBe(title(places))
  })

  it('counts the places that tie, instead of naming one of them', () => {
    expect(title(rankedPlaces({ a: 30, b: 50, c: 50 }, nameOf, 'higher'))).toBe('Median age, 2024: highest in 2 places, lowest in Adams')
    expect(title(rankedPlaces({ a: 30, b: 30 }, nameOf, 'higher'))).toBe('Median age, 2024: the same everywhere')
  })

  it('only says what the map is of when there is nothing to compare', () => {
    expect(title([])).toBe('Median age, 2024, by ZIP code')
    expect(title([{ id: 'a', name: 'Adams', value: 1 }])).toBe('Median age, 2024, by ZIP code')
  })

  it('names the state or county whose parts are drawn', () => {
    const places = rankedPlaces({ a: 30, b: 50 }, nameOf, 'higher')
    const of = (mode: 'raw' | 'yoy') => censusMapTitle({ label: 'Rent', area: 'Ohio', mode, year: '2024', places, where: 'by county' })
    expect(of('raw')).toBe('Rent in Ohio, 2024: highest in Baker, lowest in Adams')
    expect(of('yoy')).toBe('Rent in Ohio, change from the year before, 2024: highest in Baker, lowest in Adams')
  })

  it('says when the numbers are a change or a comparison', () => {
    expect(measureWords('Rent', 'raw')).toBe('Rent')
    expect(measureWords('Rent', 'yoy')).toBe('Rent, change from the year before')
    expect(measureWords('Rent', 'vs_natl')).toBe('Rent, compared with the average of the states')
  })
})

describe('exactFigure (#5538)', () => {
  it('writes dollars and counts in full', () => {
    expect(exactFigure(104_828, 'median_household_income', 'currency', 'raw')).toBe('$104,828')
    expect(exactFigure(1_234_567, 'total_population', 'count', 'raw')).toBe('1,234,567')
    expect(exactFigure(-1_500, 'net', 'currency', 'raw')).toBe('-$1,500')
  })

  it('shows the Census top code as "or more", only on the measure it belongs to', () => {
    expect(exactFigure(250_001, 'median_household_income', 'currency', 'raw')).toBe('$250,000+')
    expect(exactFigure(2_000_001, 'median_home_value', 'currency', 'raw')).toBe('$2,000,000+')
    expect(exactFigure(250_001, 'median_home_value', 'currency', 'raw')).toBe('$250,001')
  })

  it('leaves percents, minutes and changes to their own short form', () => {
    expect(exactFigure(12.3, 'poverty_rate', 'percent', 'raw')).toBeNull()
    expect(exactFigure(5, 'median_household_income', 'currency', 'yoy')).toBeNull()
  })
})
