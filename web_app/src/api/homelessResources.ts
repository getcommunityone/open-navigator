import api from '../lib/api'
import type { components } from '../lib/api.types'

/**
 * Local help listings for a place (#2314): `GET /api/homeless-resources` (#2289). Typed here by hand, mirroring the
 * route's `Resource` / `Resources` models, because `lib/api.types.ts` is generated from a running API (`npm run gen:api`).
 */
export interface HelpResource {
  resource_id: string
  name: string
  resource_type: string | null
  service_tags: string[]
  address: string | null
  /** Where inside the building, as the source wrote it ("Suite 201", "2nd Floor"); null when it names none (#2581). */
  where_inside?: string | null
  city: string | null
  state_code: string | null
  zip: string | null
  phone: string | null
  website_url: string | null
  latitude: number | null
  longitude: number | null
  /** A domestic violence shelter: phone and city only, never a pin or an address. */
  location_withheld: boolean
  distance_miles: number | null
  jurisdiction_id: string | null
  /** #2319: the organization is faith-based by its name (true), or unknown (null; never false). Never a ranking. */
  is_faith_based?: boolean | null
  /** The named network it belongs to ("Catholic Charities"); null when none is named. */
  faith_affiliation?: string | null
  source: string
  source_url: string
  attribution: string
  as_of: string | null
}

export interface HelpResources {
  available: boolean
  total: number
  items: HelpResource[]
  note: string | null
}

/** The one-at-a-time filter choices, in display order. `tag` is the API's `service_tags` value and the `?help=` value. */
export const HELP_TAGS = [
  { tag: 'shelter', label: 'Shelter' },
  { tag: 'food_pantry', label: 'Food' },
  { tag: 'health_care', label: 'Health care' },
  { tag: 'women', label: 'Women' },
  { tag: 'pets_allowed', label: 'Pets allowed' },
] as const

/** Listed on the homelessness topic site's Housing page (#5262), not on the town page's buttons. */
const HOUSING = { tag: 'transitional_housing', label: 'Transitional housing' } as const

export type HelpTag = (typeof HELP_TAGS)[number]['tag'] | (typeof HOUSING)['tag']
export const DEFAULT_HELP_TAG: HelpTag = 'shelter'
export const HELP_LIMIT = 200

/** The `?help=` value as a known tag; anything else (missing, misspelled) is the default. */
export function parseHelpTag(value: string | null | undefined): HelpTag {
  return HELP_TAGS.find((t) => t.tag === value)?.tag ?? DEFAULT_HELP_TAG
}

export function helpTagLabel(tag: HelpTag): string {
  return [...HELP_TAGS, HOUSING].find((t) => t.tag === tag)!.label
}

/** The request's query string parameters: the place and the one active tag. */
export function helpParams(jurisdictionId: string, tag: HelpTag) {
  return { jurisdiction_id: jurisdictionId, tag, limit: HELP_LIMIT }
}

export async function fetchHelpResources(jurisdictionId: string, tag: HelpTag): Promise<HelpResources> {
  const res = await api.get<HelpResources>('/homeless-resources', { params: helpParams(jurisdictionId, tag) })
  return res.data
}

/** Rows that may be drawn as a pin: located, and not withheld. A withheld row never has a pin, whatever its coordinates. */
export function pinnable(r: HelpResource): r is HelpResource & { latitude: number; longitude: number } {
  return !r.location_withheld && typeof r.latitude === 'number' && typeof r.longitude === 'number'
}

/** A web address that is safe to link: http(s) only. */
export function safeUrl(u: string | null | undefined): string | null {
  return u && /^https?:\/\//i.test(u) ? u : null
}

/** The address without the suite or floor at its end, which the "Inside" line shows once (#2581). */
export function streetOnly(address: string | null, whereInside: string | null | undefined): string | null {
  if (!address || !whereInside) return address
  const a = address.trimEnd()
  if (!a.toLowerCase().endsWith(whereInside.toLowerCase())) return address
  return a.slice(0, a.length - whereInside.length).replace(/[\s,]+$/, '') || address
}

/** The neutral label next to a faith-based provider's name (#2319): "Faith-based (Catholic Charities)"; null otherwise. */
export function faithLabel(r: Pick<HelpResource, 'is_faith_based' | 'faith_affiliation'>): string | null {
  if (r.is_faith_based !== true) return null
  return r.faith_affiliation ? `Faith-based (${r.faith_affiliation})` : 'Faith-based'
}

/** How many nearby health centers the story's "Book a health appointment" shows (#2375). */
export const NEARBY_HEALTH_LIMIT = 3

/**
 * The nearest health centers to a ZIP code (#2375): `GET /api/health-centers/nearby`. The ZIP is sent for this request
 * only: the site never stores it, puts it in the page address, or sends it to analytics.
 */
export async function fetchNearbyHealthCenters(zip: string, limit = NEARBY_HEALTH_LIMIT): Promise<HelpResources> {
  const res = await api.get<HelpResources>('/health-centers/nearby', { params: { zip, limit } })
  return res.data
}

/** A place of worship in a town and the help it gives there (#4319). One per name and city: two directories can list it. */
export interface WorshipPlace {
  key: string
  name: string
  city: string | null
  address: string | null
  help: string[]
  phone: string | null
  website: string | null
  sources: { url: string | null; attribution: string }[]
}

/** What each tag means as help a place gives. A tag about who or how (women, pets) isn't a kind of help. */
const WORSHIP_HELP: Record<string, string> = {
  food_pantry: 'Food',
  soup_kitchen: 'Meals',
  shelter: 'Shelter',
  day_shelter: 'Day shelter',
  transitional_housing: 'Transitional housing',
  health_care: 'Health care',
  mental_health: 'Mental health care',
  substance_use: 'Help with addiction',
  legal_aid: 'Legal help',
  benefits_help: 'Help with benefits',
}

/** The API's rows as one line per place, in the API's A to Z order. A row with no known kind of help is left out. */
export function worshipPlaces(items: HelpResource[]): WorshipPlace[] {
  const by = new Map<string, WorshipPlace>()
  for (const r of items) {
    const help = r.service_tags.flatMap((t) => (WORSHIP_HELP[t] ? [WORSHIP_HELP[t]!] : []))
    if (r.location_withheld || help.length === 0) continue
    const key = `${r.name.trim().toLowerCase()}|${(r.city ?? '').trim().toLowerCase()}`
    const p = by.get(key) ?? { key, name: r.name, city: r.city, address: null, help: [], phone: null, website: null, sources: [] }
    for (const h of help) if (!p.help.includes(h)) p.help.push(h)
    p.address ??= r.address
    p.phone ??= r.phone
    p.website ??= safeUrl(r.website_url)
    if (!p.sources.some((s) => s.attribution === r.attribution)) p.sources.push({ url: safeUrl(r.source_url), attribution: r.attribution })
    by.set(key, p)
  }
  return [...by.values()]
}

export async function fetchWorshipPlaces(jurisdictionId: string): Promise<HelpResources> {
  const res = await api.get<HelpResources>('/homeless-resources', {
    params: { jurisdiction_id: jurisdictionId, place_of_worship: true, limit: HELP_LIMIT },
  })
  return res.data
}

/** The local body for homelessness help and HUD's referral contact for it (#5239). */
export type PlaceContinuumOfCare = components['schemas']['PlaceContinuumOfCare']

export async function fetchContinuumOfCare(jurisdictionId: string): Promise<PlaceContinuumOfCare> {
  const res = await api.get<PlaceContinuumOfCare>('/homeless-resources/continuum-of-care', { params: { jurisdiction_id: jurisdictionId } })
  return res.data
}
