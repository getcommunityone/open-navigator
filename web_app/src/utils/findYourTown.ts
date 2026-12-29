// What Find your town does with a finished question (#5601): the words in the box when Enter is pressed, a whole ZIP our
// table doesn't hold, or the device's location. Looking opens a page and nothing else: no town is saved or followed, no
// email is asked for, and the location goes in one request body and is kept nowhere. Kept apart from the page, so it is tested.
import { withSpan } from '../instrumentation'
import api from '../lib/api'
import { whichPlace, townDoor } from '../components/home/FindMyTown'
import { askDevicePoint, noPointLine } from './devicePoint'
import { findTown, typedState, typedZip } from './findMyTown'
import type { GoverningBodyResponse } from './governingBody'
import { looksLikeStreetAddress, NO_STREET_ADDRESS } from './resolvePlace'
import type { PanelOption } from './searchPanel'
import { mayNameTown, townsFromZip } from './townSuggestions'
import { townPath } from './townPaths'

export const TYPE_A_PLACE = 'Type a city, a county or a ZIP code.'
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

/** "Tuscaloosa" out of "Tuscaloosa, AL". */
const named = (o: PanelOption) => o.label.replace(/, [A-Z]{2}$/, '').toLowerCase()
const stateOf = (o: PanelOption) => /, ([A-Z]{2})$/.exec(o.label)?.[1]

/** The one town the words can only mean: the only match, its whole name with the state, or its name when every match is in one state. */
export function onlyTown(options: readonly PanelOption[], typed: string): PanelOption | null {
  if (options.length === 1) return options[0]!
  const text = typed.trim().toLowerCase()
  if (typedZip(text)) return null
  const whole = options.filter((o) => o.label.toLowerCase() === text)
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
  if (!typedState(text) && mayNameTown(text)) {
    const offered = await towns(text).catch(() => [])
    const one = onlyTown(offered, text)
    if (one) return { kind: 'open', url: one.url! }
    if (offered.length > 0) return { kind: 'choose', title: townsTitle(offered, text), options: offered }
  }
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
