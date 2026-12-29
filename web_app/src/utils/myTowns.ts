// The reader's towns (#5524): their own town, the town kept with their account and the places they follow, each once.
// One is active at a time, in this browser: the one Home, the header and the menu's My Town open on.
import type { PlaceIdentity } from '../api/places'
import type { LocationData } from '../contexts/LocationContext'
import type { FollowItem } from '../lib/follows'
import { STATE_FIPS_TO_CODE } from './stateFips'

/** A town known by name, with its record's id when we have it. */
export interface NamedTown {
  stateCode: string
  /** A city, or a county for a reader outside any city. */
  name: string
  id?: string
}

export interface MyTown extends NamedTown {
  /** "Mobile, AL". */
  label: string
  active: boolean
  county: boolean
}

/** The kinds of place that are someone's town. A followed school district or state isn't one. */
const TOWN_TYPES = ['city', 'town', 'county']

/** "Nashville" for "Nashville (Metro Nashville and Davidson County)": the name a town is looked up by. */
export function plainTownName(name: string): string {
  return name.replace(/\s*\([^()]*\)\s*$/, '').trim() || name.trim()
}

const same = (a: string, b: string) => plainTownName(a).toLowerCase() === plainTownName(b).toLowerCase()

/** The town a saved place names; null for none, and for a whole state. */
export function ownTown(saved: Partial<LocationData> | null | undefined): NamedTown | null {
  const stateCode = (saved?.state ?? '').trim().toUpperCase()
  const name = plainTownName((saved?.city ?? '').trim() || (saved?.county ?? ''))
  if (stateCode.length !== 2 || !name) return null
  return { stateCode, name, ...(saved?.jurisdiction_id ? { id: saved.jurisdiction_id } : {}) }
}

/** Are these one town? By id when both have one, else by state and name. */
export function sameTown(a: NamedTown | null, b: NamedTown | null): boolean {
  if (!a || !b) return false
  if (a.id && b.id) return a.id === b.id
  return a.stateCode === b.stateCode && same(a.name, b.name)
}

/** A followed city, town or county as a town. Its id ends in its census number, which starts with its state's. */
function followedTown(f: FollowItem): NamedTown[] {
  if (f.target_type !== 'place' || !f.label || !TOWN_TYPES.includes(f.place_type ?? '')) return []
  const stateCode = STATE_FIPS_TO_CODE[/(\d{2})\d{3,8}$/.exec(f.target_id)?.[1] ?? '']
  return stateCode ? [{ stateCode, name: plainTownName(f.label), id: f.target_id }] : []
}

/**
 * The list, in an order that doesn't change when another town is made active: the account's town, the places followed
 * (first followed first), then the active town when it is neither. It needs no request of its own, so it is whole at once.
 */
export function myTowns(active: LocationData | null, account: LocationData | null, follows: readonly FollowItem[]): MyTown[] {
  const now = ownTown(active)
  const counties = new Set(follows.filter((f) => f.place_type === 'county').map((f) => f.target_id))
  const list: MyTown[] = []
  const add = (t: NamedTown | null, county: boolean) => {
    if (!t) return
    const twin = list.find((x) => sameTown(x, t))
    if (!twin) list.push({ ...t, label: `${t.name}, ${t.stateCode}`, active: sameTown(t, now), county })
    // The account's town is known by name; a follow or the active town brings its id.
    else if (!twin.id && t.id) Object.assign(twin, { id: t.id, active: sameTown(t, now) })
  }
  add(ownTown(account), !account?.city)
  for (const t of follows.flatMap(followedTown).reverse()) add(t, counties.has(t.id!))
  add(now, !active?.city)
  // Two followed towns can share a name: when the active town is known by name only, it is the first of them.
  const on = list.findIndex((t) => t.active)
  return list.map((t, i) => ({ ...t, active: i === on }))
}

/** What the menu calls the page: one town, or two and more. */
export function myTownsLabel(count: number): 'My Town' | 'My Towns' {
  return count > 1 ? 'My Towns' : 'My Town'
}

/**
 * What to save when one of the reader's towns is made active. The account's town comes back as the account has it, with its
 * county and school board. `county` is the town's county, when its record has been read.
 */
export function townToLocation(town: MyTown, account: LocationData | null, county?: string | null): LocationData {
  const id = town.id ? { jurisdiction_id: town.id } : {}
  if (account && sameTown(ownTown(account), town)) return { ...account, ...id }
  return town.county
    ? { state: town.stateCode, county: town.name, city: '', granularity: 'county', ...id }
    : { state: town.stateCode, county: county ?? '', city: town.name, ...id }
}

/** A place's record as the town to save; null for a school district or a state, which is no one's town. */
export function placeLocation(place: Pick<PlaceIdentity, 'jurisdiction_id' | 'jurisdiction_type' | 'name' | 'state_code' | 'county_name'>): LocationData | null {
  const state = place.state_code ?? ''
  if (!state || !TOWN_TYPES.includes(place.jurisdiction_type)) return null
  return place.jurisdiction_type === 'county'
    ? { state, county: place.name, city: '', granularity: 'county', jurisdiction_id: place.jurisdiction_id }
    : { state, county: place.county_name ?? '', city: plainTownName(place.name), jurisdiction_id: place.jurisdiction_id }
}
