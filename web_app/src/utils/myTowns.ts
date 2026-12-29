// The reader's towns (#5524): their own town, the town kept with their account and the places they follow, each once.
// One is active at a time, in this browser: the one Home, the header and the menu's My Town open on.
import type { PlaceIdentity } from '../api/places'
import type { LocationData } from '../contexts/LocationContext'
import type { FollowItem } from '../lib/follows'
import { STATE_FIPS_TO_CODE } from './stateFips'

export interface MyTown {
  id: string
  /** "Mobile, AL". */
  name: string
  active: boolean
}

/** A town known by name, with its record's id when we have it. */
export interface NamedTown {
  stateCode: string
  /** A city, or a county for a reader outside any city. */
  name: string
  id?: string
}

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase()

/** The town a saved place names; null for none, and for a whole state. */
export function ownTown(saved: Partial<LocationData> | null | undefined): NamedTown | null {
  const stateCode = (saved?.state ?? '').trim().toUpperCase()
  const name = (saved?.city ?? '').trim() || (saved?.county ?? '').trim()
  if (stateCode.length !== 2 || !name) return null
  return { stateCode, name, ...(saved?.jurisdiction_id ? { id: saved.jurisdiction_id } : {}) }
}

/** Are these one town? By id when both have one, else by state and name. */
export function sameTown(a: NamedTown | null, b: NamedTown | null): boolean {
  if (!a || !b) return false
  if (a.id && b.id) return a.id === b.id
  return a.stateCode === b.stateCode && same(a.name, b.name)
}

/** A city, town or county: not a state, and not a school district. The id ends in the place's census number. */
export function isTownId(id: string): boolean {
  return /(^|_)\d{5,10}$/.test(id) && !id.includes('school_district')
}

/** "Mobile, AL" for a followed place: its census number starts with its state's. */
function followName(f: Pick<FollowItem, 'target_id' | 'label'>): string {
  const code = STATE_FIPS_TO_CODE[/(\d{2})\d{3,8}$/.exec(f.target_id)?.[1] ?? '']
  return code ? `${f.label}, ${code}` : `${f.label}`
}

const listed = (t: NamedTown | null) => (t?.id ? [{ id: t.id, name: `${t.name}, ${t.stateCode}` }] : [])

/**
 * The list, in an order that doesn't change when another town is made active: the account's town, the places followed
 * (first followed first), then the active town when it is neither.
 */
export function myTowns(active: NamedTown | null, account: NamedTown | null, follows: readonly FollowItem[]): MyTown[] {
  const followed = follows
    .filter((f) => f.target_type === 'place' && f.label && isTownId(f.target_id))
    .map((f) => ({ id: f.target_id, name: followName(f) }))
    .reverse()
  const seen = new Set<string>()
  return [...listed(account), ...followed, ...listed(active)].flatMap((t) => {
    if (seen.has(t.id)) return []
    seen.add(t.id)
    return [{ ...t, active: t.id === active?.id }]
  })
}

/** What the menu calls the page: one town, or two and more. */
export function myTownsLabel(count: number): 'My Town' | 'My Towns' {
  return count > 1 ? 'My Towns' : 'My Town'
}

/** A place's record as the town to save; null for a school district, which is no one's town. */
export function placeLocation(place: Pick<PlaceIdentity, 'jurisdiction_id' | 'jurisdiction_type' | 'name' | 'state_code' | 'county_name'>): LocationData | null {
  const state = place.state_code ?? ''
  if (!state || place.jurisdiction_type === 'school_district' || place.jurisdiction_type === 'state') return null
  return place.jurisdiction_type === 'county'
    ? { state, county: place.name, city: '', granularity: 'county', jurisdiction_id: place.jurisdiction_id }
    : { state, county: place.county_name ?? '', city: place.name, jurisdiction_id: place.jurisdiction_id }
}
