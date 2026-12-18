// The home page's one box for a ZIP, a city or a county (#4138), never a street address (#4306). Pure steps, so the rules are tested without a browser.
import type { LocationData } from '../contexts/LocationContext'
import { stateNameToCode, STATE_CODE_TO_NAME } from './stateMapping'
import { resolveQueryToChoices, resolveZipToChoices } from './resolvePlace'
import { fetchPlace } from '../api/places'
import { fetchZipLookup, locationFromAnswer, type ZipLookup } from './zipLookup'

export interface TownChoice {
  label: string
  loc: LocationData
}

export type TownAnswer =
  | { kind: 'found'; loc: LocationData }
  /** `zip`: the ZIP these are possible answers for; its own town may not be among them. */
  | { kind: 'choose'; choices: TownChoice[]; zip?: string }
  /** The ZIP is split between cities or at the city limits, and only the reader knows which side is home. */
  | { kind: 'ask'; zip: string; lookup: ZipLookup }
  | { kind: 'none' }

/** The five digits of a ZIP, or null. A ZIP+4 is cut to its first five: the last four narrow it to a street. */
export function typedZip(text: string): string | null {
  return /^\s*(\d{5})(?:-?\d{4})?\s*$/.exec(text)?.[1] ?? null
}

/** States that share their name with a bigger city of the same name: the reader picks which one they meant. */
const ALSO_CITIES = ['new york', 'washington']

/** A state typed alone ("Alabama" or "AL"), or null. */
export function typedState(text: string): string | null {
  const t = text.trim()
  if (!t || ALSO_CITIES.includes(t.toLowerCase())) return null
  const code = t.length === 2 ? t.toUpperCase() : stateNameToCode(t)
  return STATE_CODE_TO_NAME[code] ? code : null
}

/** "Tuscaloosa, AL", or "Tuscaloosa County, AL" for a place outside any city. */
export function townLabelOf(loc: LocationData): string {
  return [loc.city || loc.county || STATE_CODE_TO_NAME[loc.state], loc.city || loc.county ? loc.state : ''].filter(Boolean).join(', ')
}

/** One choice per place, named the way the page names it. */
export function distinctTowns(choices: TownChoice[]): TownChoice[] {
  const seen = new Map<string, TownChoice>()
  for (const { loc } of choices) {
    const key = `${loc.city}|${loc.county}|${loc.state}`
    if (!seen.has(key)) seen.set(key, { label: loc.city && loc.county ? `${loc.city}, ${loc.state} (${loc.county})` : townLabelOf(loc), loc })
  }
  return [...seen.values()]
}

/** "Lexington, MA" is in Massachusetts: the geocoder also sends Kentucky's, which goes. Unchanged when no state was typed. */
export function inTypedState(text: string, towns: TownChoice[]): TownChoice[] {
  const last = (text.includes(',') ? text.split(',').pop()! : '').replace(/\d{5}(-\d{4})?/, '')
  const state = typedState(last) ?? stateOfCityName(last)
  const there = towns.filter((t) => t.loc.state === state)
  return there.length > 0 ? there : towns
}

/** After a comma, "New York" and "Washington" can only be the state. */
const stateOfCityName = (name: string): string | null => (ALSO_CITIES.includes(name.trim().toLowerCase()) ? stateNameToCode(name.trim()) : null)

/**
 * The one city whose name the reader typed ("Tuscaloosa, AL"), so its county isn't offered beside it. Null when the name
 * alone fits cities in several states, or when they typed a county.
 */
export function namedCity(text: string, towns: TownChoice[]): TownChoice | null {
  const name = text.split(',')[0]!.trim().toLowerCase()
  const cities = towns.filter((t) => t.loc.city.toLowerCase() === name)
  return cities.length === 1 && towns.every((t) => t.loc.state === cities[0]!.loc.state) ? cities[0]! : null
}

/**
 * The place behind what the reader typed. It runs when they press the button, never while they type: the geocoder sees one
 * finished question, and nothing here is kept.
 */
export async function findTown(text: string): Promise<TownAnswer> {
  const state = typedState(text)
  if (state) return { kind: 'found', loc: { state, county: '', city: '', granularity: 'state' } }
  const zip = typedZip(text)
  if (!zip) {
    const towns = inTypedState(text, distinctTowns(await resolveQueryToChoices(text)))
    if (towns.length === 0) return { kind: 'none' }
    const town = towns.length === 1 ? towns[0]! : namedCity(text, towns)
    return town ? { kind: 'found', loc: town.loc } : { kind: 'choose', choices: towns }
  }
  // Our own table first (#2927), so a ZIP we know is never sent to the geocoder. Only the town is asked about here.
  const lookup = placeOnly(await fetchZipLookup(zip).catch(() => null))
  if (lookup?.questions.length) return { kind: 'ask', zip, lookup }
  const loc = lookup && answeredTown(lookup, {})
  if (loc) return { kind: 'found', loc }
  const choices = await resolveZipToChoices(zip)
  if (choices.length === 0) return { kind: 'none' }
  return { kind: 'choose', zip, choices: await knownZipTowns(choices.map((c) => c.loc)) }
}

/** The lookup with only its question about the town, or null when it has no town for this ZIP. */
export function placeOnly(lookup: ZipLookup | null): ZipLookup | null {
  if (!lookup?.available) return null
  const questions = lookup.questions.filter((q) => q.layer === 'place')
  return questions.length || lookup.resolved.some((r) => r.layer === 'place') ? { ...lookup, questions } : null
}

/**
 * A ZIP's possible towns from the geocoder, which also names neighbourhoods and crossroads ("Murphy Place" for 35405): only
 * the cities we have a page for, then the county for a home outside them. A failed check keeps the city.
 */
export async function knownZipTowns(locs: LocationData[], lookup: typeof fetchPlace = fetchPlace): Promise<TownChoice[]> {
  const cities = locs.filter((l) => l.city)
  const known = await Promise.all(cities.map((l) => lookup({ state: l.state, city: l.city }).then((p) => p !== null, () => true)))
  return [
    ...cities.filter((_, i) => known[i]).map((loc) => ({ label: `${loc.city}, ${loc.state}`, loc })),
    ...locs.filter((l) => !l.city && l.county).map((loc) => ({ label: `Outside a city, in ${loc.county}`, loc })),
  ]
}

/** The place once every question of a split ZIP is answered; null while one is still open. */
export function answeredTown(lookup: ZipLookup, answers: Record<string, string>): LocationData | null {
  if (!lookup.questions.every((q) => answers[q.layer])) return null
  const answerFor = (layer: string) =>
    lookup.questions.find((q) => q.layer === layer)?.choices.find((c) => c.jurisdiction_id === answers[layer]) ??
    lookup.resolved.find((r) => r.layer === layer)
  const place = answerFor('place')
  if (!place?.state_code) return null
  const base = { state: place.state_code, county: answerFor('county')?.name ?? '', city: '' }
  return locationFromAnswer(base, place, answerFor('school_district')?.name ?? null)
}
