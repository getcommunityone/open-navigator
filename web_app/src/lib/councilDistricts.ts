/**
 * A city's council districts from its own published map (#4218), and the test that finds which one holds a point.
 * The point (a tap on the map, or the device's location) is tested here in the browser and never sent anywhere.
 */

export interface CouncilDistrict {
  council_district_id: string
  district_number?: number | null
  district_label: string
  is_vacant: boolean
  member_name?: string | null
  person_id?: string | null
  contact_email?: string | null
  contact_phone?: string | null
  district_url?: string | null
  polling_place?: string | null
  polling_note?: string | null
  /** A point inside the district, where the map puts its number. */
  label_lat: number
  label_lon: number
  geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon
}

export interface CouncilDistricts {
  jurisdiction_id: string
  jurisdiction_name: string
  available: boolean
  districts: CouncilDistrict[]
  source_map_url?: string | null
  read_at?: string | null
}

type Ring = number[][]

/** Even-odd ray test of one ring; coordinates are [lon, lat]. */
function inRing(ring: Ring, lon: number, lat: number): boolean {
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]!
    const [xj, yj] = ring[j]!
    if (yi! > lat !== yj! > lat && lon < ((xj! - xi!) * (lat - yi!)) / (yj! - yi!) + xi!) inside = !inside
  }
  return inside
}

/** Inside the outer ring and outside every hole. */
function inPolygon(rings: Ring[], lon: number, lat: number): boolean {
  const [outer, ...holes] = rings
  return Boolean(outer) && inRing(outer!, lon, lat) && !holes.some((h) => inRing(h, lon, lat))
}

export function contains(g: CouncilDistrict['geometry'], lat: number, lon: number): boolean {
  if (g.type === 'Polygon') return inPolygon(g.coordinates as Ring[], lon, lat)
  if (g.type === 'MultiPolygon') return (g.coordinates as Ring[][]).some((p) => inPolygon(p, lon, lat))
  return false
}

/** The district holding the point, or null when it is outside every district (outside the city, say). */
export function districtAt(districts: readonly CouncilDistrict[], lat: number, lon: number): CouncilDistrict | null {
  return districts.find((d) => contains(d.geometry, lat, lon)) ?? null
}

/** "Tuscaloosa has 7 council districts" — the map's takeaway title, from the districts we hold. */
export function districtsTitle(data: Pick<CouncilDistricts, 'jurisdiction_name' | 'districts'>): string {
  const n = data.districts.length
  return `${data.jurisdiction_name} has ${n} council ${n === 1 ? 'district' : 'districts'}`
}
