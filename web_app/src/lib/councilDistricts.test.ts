import { describe, expect, it } from 'vitest'
import { contains, districtAt, districtsTitle, type CouncilDistrict } from './councilDistricts'

const square = (x0: number, y0: number, x1: number, y1: number) => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
]
const d = (id: string, geometry: CouncilDistrict['geometry']): CouncilDistrict => ({
  council_district_id: id,
  district_label: `District ${id}`,
  is_vacant: false,
  label_lat: 0,
  label_lon: 0,
  geometry,
})

// Coordinates are [lon, lat], as GeoJSON has them.
const one = d('1', { type: 'Polygon', coordinates: [square(-87.6, 33.2, -87.5, 33.3), square(-87.56, 33.24, -87.54, 33.26)] })
const two = d('2', { type: 'MultiPolygon', coordinates: [[square(-87.5, 33.2, -87.4, 33.3)], [square(-87.3, 33.2, -87.2, 33.3)]] })

describe('council district point test (#4218)', () => {
  it('finds the district holding a point, lat then lon', () => {
    expect(districtAt([one, two], 33.21, -87.59)?.council_district_id).toBe('1')
    expect(districtAt([one, two], 33.25, -87.45)?.council_district_id).toBe('2')
    // The second part of a multi-part district.
    expect(districtAt([one, two], 33.25, -87.25)?.council_district_id).toBe('2')
  })

  it('leaves out a hole and anywhere outside every district', () => {
    expect(contains(one.geometry, 33.25, -87.55)).toBe(false)
    expect(districtAt([one, two], 33.25, -87.35)).toBeNull()
    expect(districtAt([one, two], 34, -87.55)).toBeNull()
  })

  it('titles the map with the count we hold', () => {
    expect(districtsTitle({ jurisdiction_name: 'Tuscaloosa', districts: [one, two] })).toBe('Tuscaloosa has 2 council districts')
    expect(districtsTitle({ jurisdiction_name: 'Testville', districts: [one] })).toBe('Testville has 1 council district')
  })
})
