import { describe, expect, it } from 'vitest'
import { countyMeetingSums, rollUpCounties, type RollPlace } from './countyRollup'

type P = RollPlace & { id: string }
const ids = new Set(['01125', '01089'])
const project = (lon: number, lat: number): [number, number] => [lon, lat]
// A stand-in for the county shapes: east of x=10 is Madison, west is Tuscaloosa.
const countyAt = (x: number) => (x > 10 ? '01089' : '01125')

describe('a town counts toward its county (#2916)', () => {
  it('rolls a town and the county government into the county the API named', () => {
    const places: P[] = [
      { id: 'county', jurisdiction_type: 'county', geoid: '01125', county_geoid: '01125', meetings: 2 },
      { id: 'town', jurisdiction_type: 'city', geoid: '0177256', county_geoid: '01125', latitude: 33, longitude: 50, meetings: 9 },
    ]
    const r = rollUpCounties(places, ids, project, countyAt)
    // The API's county wins over the point (50 would fall in Madison).
    expect(countyMeetingSums(r.byCounty).get('01125')).toBe(11)
    expect(r.byCounty.has('01089')).toBe(false)
    expect(r.unplaced).toEqual([])
  })
  it('places a government the API gave no county by its coordinates, and reports one with neither', () => {
    const places: P[] = [
      { id: 'school', jurisdiction_type: 'school_district', county_geoid: null, latitude: 33, longitude: 5, meetings: 4 },
      { id: 'lost', jurisdiction_type: 'school_district', meetings: 3 },
    ]
    const r = rollUpCounties(places, ids, project, countyAt)
    expect(countyMeetingSums(r.byCounty).get('01125')).toBe(4)
    expect(r.unplaced.map((p) => (p as P).id)).toEqual(['lost'])
  })
  it('counts a consolidated city-county once: one government row, one county', () => {
    const places: P[] = [{ id: 'both', jurisdiction_type: 'county', geoid: '01089', county_geoid: '01089', meetings: 7 }]
    expect(countyMeetingSums(rollUpCounties(places, ids, project, countyAt).byCounty).get('01089')).toBe(7)
  })
})
