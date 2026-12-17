// #244 (CORE-4.1): plain words for `GET /api/governing-body`, which says whether the city, the town or the county
// governs an address, by Census boundaries. Every name comes from the response; nothing is guessed. A body that our
// jurisdictions table doesn't hold comes back with a null id, so it gets no link.
import { townPath } from './townPaths'

export type GoverningBasis = 'incorporated_place' | 'town_or_township' | 'county'

export interface GoverningBodyRef {
  jurisdiction_id: string | null
  name: string
  jurisdiction_type?: string | null
  geoid: string
  state_code?: string | null
}

export interface GoverningBodyResponse {
  matched_address: string | null
  governing: GoverningBodyRef | null
  county: GoverningBodyRef | null
  unincorporated: boolean | null
  basis: GoverningBasis | null
  source: string
}

export interface GoverningBodyAnswer {
  /** The headline: who governs local matters here. */
  headline: string
  /** One line on why, from the boundary the address falls in. */
  why: string
  /** The county line, when the county is a different body from the governing one. */
  countyLine: string | null
  /** The body's front page, when we hold it. */
  href: string | null
  countyHref: string | null
}

/** Where a body's page is: the place's front page, by our jurisdiction id. */
export function bodyHref(body: GoverningBodyRef | null): string | null {
  return body?.jurisdiction_id ? townPath(body.jurisdiction_id) : null
}

/** Plain words for the answer, or `null` when Census couldn't match the address. */
export function describeGoverningBody(r: GoverningBodyResponse | null | undefined): GoverningBodyAnswer | null {
  if (!r || !r.basis || !r.governing) return null
  const gov = r.governing.name
  const county = r.county?.name ?? null
  const sameBody = !r.county || r.county.geoid === r.governing.geoid
  let why: string
  if (r.basis === 'incorporated_place') {
    why = `The address is inside the limits of ${gov}, so ${gov} governs local matters such as zoning, police and city services.`
  } else if (r.basis === 'town_or_township') {
    why = `The address is outside any city's limits, in ${gov}, which governs local matters here.`
  } else {
    why = `The address is outside any city's limits (unincorporated), so ${gov} governs local matters here.`
  }
  return {
    headline: `${gov} governs this address`,
    why,
    countyLine: !sameBody && county ? `${county} governs county matters here, such as courts, property records and county roads.` : null,
    href: bodyHref(r.governing),
    countyHref: sameBody ? null : bodyHref(r.county),
  }
}
