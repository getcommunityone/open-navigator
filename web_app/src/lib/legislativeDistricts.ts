/**
 * The state senate, state house and U.S. House district for a point (#4404), from `POST /api/governing-body/districts`.
 * The point goes only in the request body, once, when the reader asks: never in a link, analytics or storage.
 */

export interface DistrictMember {
  name: string
  person_id?: string | null
  role_title?: string | null
}

export interface LegislativeDistrict {
  layer: 'sldu' | 'sldl' | 'cd'
  geoid: string
  legislative_district_id?: string | null
  district_label: string
  members: DistrictMember[]
}

export interface LegislativeDistricts {
  state_senate?: LegislativeDistrict | null
  state_house?: LegislativeDistrict | null
  us_house?: LegislativeDistrict | null
  source: string
}

/** One line per chamber, in the order a reader thinks of them; a chamber the point has none of is left out. */
export function districtLines(data: LegislativeDistricts): { chamber: string; district: LegislativeDistrict }[] {
  const lines: { chamber: string; district: LegislativeDistrict | null | undefined }[] = [
    { chamber: 'State senate', district: data.state_senate },
    { chamber: 'State house', district: data.state_house },
    { chamber: 'U.S. House', district: data.us_house },
  ]
  return lines.filter((l): l is { chamber: string; district: LegislativeDistrict } => Boolean(l.district))
}

