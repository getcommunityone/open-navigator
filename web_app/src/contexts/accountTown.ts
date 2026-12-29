import type { LocationData } from './LocationContext'
import { stateNameToCode } from '../utils/stateMapping'

/**
 * A signed-in person's town is kept with the account (#5514), so the site opens on it on any phone or computer. The
 * account holds a state, a county, a city and a school board (`PATCH /api/auth/profile`): never a street address,
 * coordinates or anything else about where a person is (AGENTS.md, "Our users' data").
 */
export interface AccountTown {
  state?: string | null
  county?: string | null
  city?: string | null
  school_board?: string | null
}

/** Is this a place the site can open on: a state with a city, or a county or state picked on its own? */
export function isPlace(place: Partial<LocationData> | null | undefined): boolean {
  if (!place?.state) return false
  return !!place.city || place.granularity === 'state' || (place.granularity === 'county' && !!place.county)
}

/** Does the account already have a town (or a county or a state picked as one)? */
export function hasAccountTown(user: AccountTown | null | undefined): boolean {
  return !!(user?.state ?? '').trim()
}

/** The place an account's town opens as, or null when the account has none. */
export function placeFromAccount(user: AccountTown | null | undefined): LocationData | null {
  const state = (user?.state ?? '').trim()
  if (!state) return null
  const city = (user?.city ?? '').trim()
  const county = (user?.county ?? '').trim()
  return {
    state: stateNameToCode(state),
    county,
    city,
    ...(city ? {} : { granularity: county ? ('county' as const) : ('state' as const) }),
    ...(user?.school_board ? { school_board: user.school_board } : {}),
  }
}

/** What is sent to the account for a picked place. A typed address, coordinates and the record id are left out. */
export function accountTownBody(place: LocationData) {
  return {
    state: place.state,
    county: place.county || '',
    city: place.city || '',
    school_board: place.school_board || '',
    profile_completed: true,
  }
}

/** "Tuscaloosa, AL", "Lee County, AL" or "AL": how the picker names a saved place when it asks to keep it. */
export function townLabel(place: Partial<LocationData> | null | undefined): string | null {
  if (!isPlace(place)) return null
  return [(place?.city ?? '').trim() || (place?.county ?? '').trim(), place?.state].filter(Boolean).join(', ')
}

/**
 * The record id of the account's town, remembered in this browser (#5524). The account holds the town's name only, and a
 * name can fit two towns of one state. It is the same id the browser's saved place holds: nothing new about the person.
 */
const ACCOUNT_TOWN_ID_KEY = 'account_town_id'
const townKey = (state: string, name: string) => `${state} ${name}`.trim().toLowerCase()

export function rememberAccountTownId(state: string, name: string, id: string): void {
  try {
    localStorage.setItem(ACCOUNT_TOWN_ID_KEY, JSON.stringify([townKey(state, name), id]))
  } catch {
    /* storage refused: the town still opens by its name */
  }
}

/** The remembered id, for that name only: an account whose town has changed since has none. */
export function accountTownId(state: string, name: string): string | undefined {
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(ACCOUNT_TOWN_ID_KEY) ?? 'null')
    return Array.isArray(kept) && kept[0] === townKey(state, name) && typeof kept[1] === 'string' ? kept[1] : undefined
  } catch {
    return undefined
  }
}

export type TownStep = 'none' | 'keep' | 'ask'

/**
 * What the header asks once we know whether a person is signed in. It asks once per browser, and nothing is sent to
 * the account until the person answers:
 * - `none`: signed out, the account already has a town, or this browser has already asked.
 * - `keep`: the account has no town and this browser has one, picked before the sign-in ("Nothing stored", the ZIP
 *   box said then). The picker asks whether to keep it with the account.
 * - `ask`: neither has one. The picker asks for a town.
 */
export function townStep({
  signedIn,
  user,
  saved,
  asked,
}: {
  signedIn: boolean
  user: AccountTown | null | undefined
  saved: Partial<LocationData> | null | undefined
  asked: boolean
}): TownStep {
  if (!signedIn || !user || hasAccountTown(user) || asked) return 'none'
  return isPlace(saved) ? 'keep' : 'ask'
}

/** Set once the picker has opened by itself after a sign-in, so it never opens by itself again in this browser. */
export const TOWN_ASKED_KEY = 'town_asked_after_sign_in'

/** Has this browser already asked? A browser that refuses storage counts as asked, so it isn't asked on every page. */
export function townAsked(): boolean {
  try {
    return localStorage.getItem(TOWN_ASKED_KEY) === '1'
  } catch {
    return true
  }
}

export function markTownAsked(): void {
  try {
    localStorage.setItem(TOWN_ASKED_KEY, '1')
  } catch {
    /* storage refused: townAsked() already answers true */
  }
}

/** After a save that failed, the next visit asks again (#5514): the person meant to keep a town and the account has none. */
export function forgetTownAsked(): void {
  try {
    localStorage.removeItem(TOWN_ASKED_KEY)
  } catch {
    /* storage refused: nothing was kept to forget */
  }
}

/** How a place was picked in the town picker: looked up by ZIP, city or county, or opened from the saved places. */
export type PickHow = 'lookup' | 'saved'

/**
 * Does this pick become the account's town? (#5514) A town looked up in the picker does, and so does any pick that
 * answers the welcome. A saved place opened from the plain picker is a visit: the account's town stays as it is.
 */
export function keepsWithAccount(how: PickHow, welcome: boolean): boolean {
  return welcome || how === 'lookup'
}

/**
 * What the picker does once a pick or Keep is answered (#5514): close, or stay open and say the account didn't keep
 * the town. After that trouble the next visit asks again.
 */
export async function afterPick(work: Promise<boolean> | void): Promise<'close' | 'trouble'> {
  if ((await work) !== false) return 'close'
  forgetTownAsked()
  return 'trouble'
}

/** Save a picked place as the account's town. False when signed out, refused or offline; it never throws. */
export async function saveAccountTown(
  place: LocationData,
  send: (url: string, init: RequestInit) => Promise<Response>,
  token: string | null,
): Promise<boolean> {
  if (!token) return false
  try {
    const response = await send('/api/auth/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(accountTownBody(place)),
    })
    return response.ok
  } catch {
    return false
  }
}
