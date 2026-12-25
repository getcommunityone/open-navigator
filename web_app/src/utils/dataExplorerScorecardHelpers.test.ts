// #5243: the scorecard opens from the site's own links (?state=AL&city=Tuscaloosa), not only from FIPS numbers.
import { describe, expect, it } from 'vitest'
import { newestVintageWithFigures, placeGeoid7ForCity, stateFipsFromParam } from './dataExplorerScorecardHelpers'

const STATES = [
  { fips: '01', code: 'AL' },
  { fips: '13', code: 'GA' },
]

describe('stateFipsFromParam', () => {
  it('reads a two-letter code or a FIPS number', () => {
    for (const v of ['AL', 'al', '01', '1']) expect(stateFipsFromParam(v, STATES), v).toBe('01')
  })
  it('is null for anything else', () => {
    for (const v of [null, '', 'ZZ', '99', 'Alabama']) expect(stateFipsFromParam(v, STATES)).toBeNull()
  })
})

describe('placeGeoid7ForCity', () => {
  const trends = {
    byGeoid: {
      '0177256': { NAME: 'Tuscaloosa city, Alabama' },
      '0100001': { NAME: 'Twin town, Alabama' },
      '0100002': { NAME: 'Twin city, Alabama' },
      '1377256': { NAME: 'Tuscaloosa city, Georgia' },
    },
  }
  it('finds the city by name in its own state', () => {
    expect(placeGeoid7ForCity('Tuscaloosa', trends, '01')).toBe('0177256')
    expect(placeGeoid7ForCity('tuscaloosa city', trends, '01')).toBe('0177256')
  })
  it('never guesses', () => {
    expect(placeGeoid7ForCity('Twin', trends, '01')).toBeNull()
    expect(placeGeoid7ForCity('Nowhere', trends, '01')).toBeNull()
    expect(placeGeoid7ForCity('Tuscaloosa', null, '01')).toBeNull()
  })
})

describe('newestVintageWithFigures', () => {
  const years = ['2011', '2012', '2013', '2022', '2023', '2024']
  it('keeps the latest year when the area has a figure for it', () => {
    expect(newestVintageWithFigures({ NAME: 'A', income: { '2022': 1, '2024': 2 } }, years, '2024')).toBe('2024')
  })
  it('goes back to the newest year the area has any figure for', () => {
    expect(newestVintageWithFigures({ NAME: 'A', income: { '2012': 1, '2022': 2 }, age: { '2012': 3 } }, years, '2024')).toBe('2022')
  })
  it('stays on the latest year when there are no figures, or no area', () => {
    expect(newestVintageWithFigures({ NAME: 'A', income: { '2022': null } }, years, '2024')).toBe('2024')
    expect(newestVintageWithFigures(undefined, years, '2024')).toBe('2024')
  })
})
