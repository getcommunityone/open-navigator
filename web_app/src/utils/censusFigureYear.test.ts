import { describe, expect, it } from 'vitest'
import { nearestYear, otherYearNote, yearsToTry, yearsWithFigures } from './censusFigureYear'

// Test fixtures only: small made-up figures, never served.
const town = (income: Record<string, number>) => ({ NAME: 'A town', income })

describe('which year a map shows (#5538)', () => {
  it('looks at the year asked for, then back in time, then forward', () => {
    expect(yearsToTry(['2009', '2012', '2022', '2024'], '2015')).toEqual(['2015', '2012', '2009', '2022', '2024'])
    expect(yearsToTry(['2024', '2009'], '2024')).toEqual(['2024', '2009'])
  })

  it('shows the newest year we hold up to the one asked for, else the first one after it', () => {
    const held = ['2009', '2012', '2022']
    expect(nearestYear(held, '2024')).toBe('2022')
    expect(nearestYear(held, '2015')).toBe('2012')
    expect(nearestYear(held, '2012')).toBe('2012')
    expect(nearestYear(['2019', '2024'], '2010')).toBe('2019')
    expect(nearestYear([], '2024')).toBeNull()
  })

  it('counts a year only when at least half as many places have a figure as in the fullest year', () => {
    const places = { a: town({ '2012': 1, '2022': 2 }), b: town({ '2012': 1, '2022': 2 }), c: town({ '2012': 1 }), d: town({ '2012': 1, '2023': 5 }) }
    expect(yearsWithFigures(places, 'income')).toEqual(['2012', '2022'])
    expect(yearsWithFigures(places, 'rent')).toEqual([])
    expect(yearsWithFigures(null, 'income')).toEqual([])
  })

  it('does not take the Census\'s "not available" number for a figure', () => {
    expect(yearsWithFigures({ a: town({ '2022': -666_666_666 }) }, 'income')).toEqual([])
  })

  it('says so when the figures are from another year, and nothing when they are not', () => {
    expect(otherYearNote('City and town', '2022', '2024')).toBe('City and town figures are for 2022: we don’t have them for 2024.')
    expect(otherYearNote('City and town', '2022', '2022')).toBeNull()
  })
})
