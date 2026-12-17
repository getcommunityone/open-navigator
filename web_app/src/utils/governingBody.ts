// #244 (CORE-4.1): plain words for `POST /api/governing-body`, which says whether the city, the town or the county
// governs a point, by Census boundaries. Every name comes from the response; nothing is guessed. A body that our
// jurisdictions table doesn't hold comes back with a null id, so it gets no link.
import { countyOf, isUnincorporated, type ZipChoice, type ZipLookup, type ZipResolved } from './zipLookup'

export type GoverningBasis = 'incorporated_place' | 'town_or_township' | 'county'

export interface GoverningBodyRef {
  jurisdiction_id: string | null
  name: string
  jurisdiction_type?: string | null
  geoid: string
  state_code?: string | null
}

export interface GoverningBodyResponse {
  governing: GoverningBodyRef | null
  county: GoverningBodyRef | null
  unincorporated: boolean | null
  basis: GoverningBasis | null
  source: string
}

export interface GoverningBodyAnswer {
  /** The headline: who governs local matters here. */
  headline: string
  /** One line on why, from the boundary the point falls in. */
  why: string
  /** The county line, when the county is a different body from the governing one. */
  countyLine: string | null
  /** The body's meetings page, when we hold it. */
  href: string | null
  countyHref: string | null
}

/** Where a body's page is: its meetings, by our jurisdiction id. */
export function bodyHref(body: GoverningBodyRef | null): string | null {
  return body?.jurisdiction_id ? `/jurisdiction/${encodeURIComponent(body.jurisdiction_id)}/meetings` : null
}

const countyMatters = (county: string) => `${county} governs county matters here, such as courts, property records and county roads.`

/** Plain words for the answer, or `null` when the point is in no area Census knows. */
export function describeGoverningBody(r: GoverningBodyResponse | null | undefined): GoverningBodyAnswer | null {
  if (!r || !r.basis || !r.governing) return null
  const gov = r.governing.name
  const county = r.county?.name ?? null
  const sameBody = !r.county || r.county.geoid === r.governing.geoid
  let why: string
  if (r.basis === 'incorporated_place') {
    why = `You are inside the limits of ${gov}, so ${gov} governs local matters such as zoning, police and city services.`
  } else if (r.basis === 'town_or_township') {
    why = `You are outside any city's limits, in ${gov}, which governs local matters here.`
  } else {
    why = `You are outside any city's limits (unincorporated), so ${gov} governs local matters here.`
  }
  return {
    headline: `${gov} governs where you are`,
    why,
    countyLine: !sameBody && county ? countyMatters(county) : null,
    href: bodyHref(r.governing),
    countyHref: sameBody ? null : bodyHref(r.county),
  }
}

/**
 * Who governs a ZIP code (#4312), from the boundary lookup. `choice` is the side of the city limits the reader picked; without
 * one the ZIP has a single answer for nearly all its homes (the 95% rule), so the words say "most of". Null when the ZIP has no
 * place on record, or still has a question open.
 */
export function describeZip(lookup: ZipLookup, choice: ZipChoice | null = null): GoverningBodyAnswer | null {
  const place: ZipChoice | ZipResolved | undefined = choice ?? lookup.resolved.find((r) => r.layer === 'place')
  if (!place) return null
  const outside = isUnincorporated(place.name)
  // The button's name, where the bare one is unclear: "Monroe (town)".
  const gov = outside ? countyOf(place.name) : (choice?.label ?? place.name)
  const county = lookup.resolved.find((r) => r.layer === 'county')
  const link = (id: string) => `/jurisdiction/${encodeURIComponent(id)}/meetings`
  const other = county && county.jurisdiction_id !== place.jurisdiction_id ? county : null
  return {
    headline: choice ? `${gov} governs your home` : `${gov} governs most of ZIP code ${lookup.zip}`,
    why: !choice
      ? 'A ZIP code is an area, so a few homes in it can have another government. To be sure, use your location when you are at home.'
      : outside
        ? `Outside the city limits, ${gov} governs local matters.`
        : `${gov} governs local matters such as zoning and public safety.`,
    countyLine: other ? countyMatters(other.name) : null,
    href: link(place.jurisdiction_id),
    countyHref: other ? link(other.jurisdiction_id) : null,
  }
}
