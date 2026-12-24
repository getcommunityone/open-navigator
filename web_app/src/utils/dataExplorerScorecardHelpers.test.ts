// #5243: the scorecard opens from the site's own links (?state=AL&city=Tuscaloosa), not only from FIPS numbers.
import { describe, expect, it } from 'vitest'
import { placeGeoid7ForCity, stateFipsFromParam } from './dataExplorerScorecardHelpers'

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
