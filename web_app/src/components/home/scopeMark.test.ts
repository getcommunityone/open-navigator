import { describe, expect, it } from 'vitest'
import { scopeMark } from './scopeMark'

const tusc = { jurisdiction_id: 'a', jurisdiction_name: 'Tuscaloosa city', jurisdiction_type: 'municipality', meetings: 4 }
const county = { jurisdiction_id: 'b', jurisdiction_name: 'Tuscaloosa County', jurisdiction_type: 'county', meetings: 2 }
const hoover = { jurisdiction_id: 'c', jurisdiction_name: 'Hoover city', jurisdiction_type: 'municipality', meetings: 3 }
const byCounty = new Map([
  ['01125', [tusc, county]],
  ['01073', [hoover]],
])
const rings = [
  { x: 10, y: 20, place: tusc, county: '01125' },
  { x: 50, y: 60, place: hoover, county: '01073' },
]

describe("the reader's town on the drilled state map (#2433)", () => {
  it("marks the picked city's county and its town", () => {
    expect(scopeMark('Tuscaloosa', byCounty, rings)).toEqual({ county: '01125', town: { x: 10, y: 20 } })
    expect(scopeMark(' tuscaloosa ', byCounty, rings)?.county).toBe('01125')
  })

  it('marks nothing with no city in scope, or a city the state has no meetings for', () => {
    expect(scopeMark(null, byCounty, rings)).toBeNull()
    expect(scopeMark('', byCounty, rings)).toBeNull()
    expect(scopeMark('Mobile', byCounty, rings)).toBeNull()
  })

  it('a county government is not the town', () => {
    expect(scopeMark('Tuscaloosa County', byCounty, rings)).toBeNull()
  })

  it('a town without a spot still marks its county', () => {
    expect(scopeMark('Hoover', byCounty, [])).toEqual({ county: '01073', town: null })
  })
})
