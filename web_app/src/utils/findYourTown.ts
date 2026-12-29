// What Find your town does with a finished question (#5601): the words in the box when Enter is pressed, a whole ZIP our
// table doesn't hold, or the device's location. Looking opens a page and nothing else: no town is saved or followed, no
// email is asked for, and the location goes in one request body and is kept nowhere. Kept apart from the page, so it is tested.
import { withSpan } from '../instrumentation'
import api from '../lib/api'
import { whichPlace, townDoor } from '../components/home/FindMyTown'
import { askDevicePoint, noPointLine } from './devicePoint'
import { findTown, typedState, typedZip } from './findMyTown'
import type { GoverningBodyResponse } from './governingBody'
import { PLAIN_NAMES } from './plainNames'
import { looksLikeStreetAddress, NO_STREET_ADDRESS } from './resolvePlace'
import type { PanelGroup, PanelOption } from './searchPanel'
import { STATE_CODE_TO_NAME } from './stateMapping'
import { mayNameTown, townsFromZip } from './townSuggestions'
import { townPath } from './townPaths'

export const TYPE_A_PLACE = 'Type a city, a county or a ZIP code.'
export const WHOLE_ZIP = 'Type a 5-digit ZIP code.'
/** While the reader types: Enter still looks for what the search doesn't hold, such as a neighborhood. */
export const LOOK_FURTHER = 'We don’t have a town by that name. Check the spelling, or press Enter to look further.'
export const NO_SUCH_PLACE = 'We couldn’t find that place. Try a city and state, like “Tuscaloosa, AL”.'
export const NO_SUCH_ZIP = 'We couldn’t find that ZIP code. Try your city and state instead.'
export const LOOKUP_FAILED = 'We couldn’t look that up right now. Please try again.'
export const NO_TOWN_HERE = 'We don’t know of a city, town or county where you are. Use your ZIP code instead.'
export const LOCATION_LOOKUP_FAILED = 'We couldn’t look up your location right now. Use your ZIP code instead.'
export const noPageHere = (name: string) => `You are in ${name}. We don’t have a page for it yet.`

export type Look =
  | { kind: 'open'; url: string }
  | { kind: 'choose'; title: string; options: PanelOption[] }
  | { kind: 'say'; line: string }

const say = (line: string): Look => ({ kind: 'say', line })

/** The words over the towns on offer. A ZIP in more than one place is the only question we ask. */
export function townsTitle(options: readonly PanelOption[], typed: string): string {
  const zip = typedZip(typed)
  return zip && options.length > 1 ? `ZIP code ${zip} can cover more than one place. Which one is home?` : 'Towns'
}

/** A state typed alone, as a row that opens the list of its places: what Enter opens is on the screen before it is pressed. */
export function statePlaces(typed: string): PanelOption | null {
  const state = typedState(typed)
  if (!state) return null
  return { label: `${PLAIN_NAMES.allPlaces} in ${STATE_CODE_TO_NAME[state]}`, icon: 'town', url: townDoor({ state, county: '', city: '' }) }
}

/** The rows under the box while the reader types. */
export function rowsWhileTyping(typed: string, offered: readonly PanelOption[]): PanelGroup[] {
  const state = statePlaces(typed)
  return [
    { options: state ? [state] : [] },
    { title: townsTitle(offered, typed), options: [...offered] },
  ].filter((g) => g.options.length > 0)
}

/** The line under the box while the reader types; '' when the rows, or the lookup of a whole ZIP, are the answer. */
export function lineWhileTyping(typed: string, offers: { failed: boolean; none: boolean }): string {
  if (looksLikeStreetAddress(typed)) return NO_STREET_ADDRESS
  if (offers.failed) return LOOKUP_FAILED
  return offers.none && !typedZip(typed) && !typedState(typed) ? LOOK_FURTHER : ''
}

const plain = (words: string) => words.toLowerCase().replace(/[\s,]+/g, ' ').trim()
/** "tuscaloosa" out of "Tuscaloosa, AL". */
const named = (o: PanelOption) => plain(o.label.replace(/, [A-Z]{2}$/, ''))
const stateOf = (o: PanelOption) => /, ([A-Z]{2})$/.exec(o.label)?.[1]
/** Its whole name, with the state's letters or its name: "Tuscaloosa, AL" or "Tuscaloosa Alabama". */
const isWhole = (o: PanelOption, text: string) =>
  text === plain(o.label) || text === `${named(o)} ${(STATE_CODE_TO_NAME[stateOf(o) ?? ''] ?? '').toLowerCase()}`

/** The one town the words can only mean: the only match, its whole name with the state, or its name when every match is in one state. */
export function onlyTown(options: readonly PanelOption[], typed: string): PanelOption | null {
  if (options.length === 1) return options[0]!
  const text = plain(typed)
  if (typedZip(text)) return null
  const whole = options.filter((o) => isWhole(o, text))
  if (whole.length === 1) return whole[0]!
  const byName = options.filter((o) => named(o) === text)
  return byName.length === 1 && options.every((o) => stateOf(o) === stateOf(byName[0]!)) ? byName[0]! : null
}

/**
 * The words in the box, when Enter is pressed. `towns` is the search every box uses (`fetchTowns`). What it doesn't know (a
 * ZIP with only PO boxes, a neighborhood) goes to the lookup Home's box uses, and a state alone opens the list of its places.
 */
export async function lookForTown(
  typed: string,
  towns: (typed: string) => Promise<PanelOption[]>,
  find: typeof findTown = findTown,
): Promise<Look> {
  const text = typed.trim()
  if (!text) return say(TYPE_A_PLACE)
  if (looksLikeStreetAddress(text)) return say(NO_STREET_ADDRESS)
  const state = statePlaces(text)
  if (state) return { kind: 'open', url: state.url! }
  // The geocoder reads part of a ZIP as a house number and answers with cities anywhere ("3540" gave Ames, IA).
  if (/^[\d\s-]+$/.test(text) && !typedZip(text)) return say(WHOLE_ZIP)
  if (mayNameTown(text)) {
    const offered = await towns(text).catch(() => null)
    const one = offered && onlyTown(offered, text)
    if (one) return { kind: 'open', url: one.url! }
    if (offered?.length) return { kind: 'choose', title: townsTitle(offered, text), options: offered }
    // The geocoder takes three letters or more.
    if (text.length < 3) return say(offered ? NO_SUCH_PLACE : LOOKUP_FAILED)
  } else if (text.length < 3) return say(TYPE_A_PLACE)
  const answer = await find(text)
  if (answer.kind === 'found') return { kind: 'open', url: townDoor(answer.loc) }
  if (answer.kind === 'none') return say(typedZip(text) ? NO_SUCH_ZIP : NO_SUCH_PLACE)
  if (answer.kind === 'ask') {
    const options = townsFromZip(answer.lookup)
    return { kind: 'choose', title: townsTitle(options, text), options }
  }
  return {
    kind: 'choose',
    title: whichPlace(answer.choices, answer.zip),
    options: answer.choices.map((c) => ({ label: c.label, icon: 'town', url: townDoor(c.loc) })),
  }
}

/** The page of the city, town or county the device is in, or one line that says why not; null once the reader has moved on. */
export async function lookHere(current: () => boolean, ask: typeof askDevicePoint = askDevicePoint): Promise<Look | null> {
  const point = await ask()
  if (!current()) return null
  if (typeof point === 'string') return say(noPointLine(point))
  try {
    const { data } = await withSpan('find_town.here', () => api.post<GoverningBodyResponse>('/governing-body', point))
    if (!data.governing) return say(NO_TOWN_HERE)
    const { jurisdiction_id: id, name } = data.governing
    return id ? { kind: 'open', url: townPath(id) } : say(noPageHere(name))
  } catch {
    return say(LOCATION_LOOKUP_FAILED)
  }
}
