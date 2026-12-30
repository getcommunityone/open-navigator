// #4216: plain words for `POST /api/near-home`, what our records hold within a mile of a reader or in their ZIP code. Every name, count and
// distance comes from the response. A kind that couldn't be read says so; it is never shown as none.
import type { components } from '../lib/api.types'

export type NearHome = components['schemas']['NearHome']
export type NearItem = components['schemas']['NearItem']
export type NearKind = NearItem['kind']

/** The kinds in the order a reader sees them, with the words for a heading and for "none of these". */
export const NEAR_KINDS: { kind: NearKind; title: string; none: string }[] = [
  { kind: 'decision', title: 'Local decisions', none: 'local decisions' },
  { kind: 'food', title: 'Food', none: 'food pantries' },
  { kind: 'shelter', title: 'Shelter', none: 'shelters' },
  { kind: 'health', title: 'Health care', none: 'hospitals or health centers' },
  { kind: 'jobs', title: 'Job centers', none: 'job centers' },
  { kind: 'data_center', title: 'Data centers', none: 'data centers' },
]

export interface NearGroup {
  kind: NearKind
  title: string
  items: NearItem[]
  /** "The 5 newest of 71" for decisions, "The 5 nearest of 9" for places, or null when every one is listed. */
  shown: string | null
}

export function nearGroups(data: NearHome): NearGroup[] {
  return NEAR_KINDS.flatMap(({ kind, title }) => {
    const items = data.items.filter((i) => i.kind === kind)
    if (items.length === 0) return []
    const total = data.counts[kind] ?? items.length
    const some = total > items.length
    const shown = !some ? null : data.scope === 'zip' ? `${items.length} of ${total.toLocaleString()}` : `The ${items.length} ${kind === 'decision' ? 'newest' : 'nearest'} of ${total.toLocaleString()}`
    return [{ kind, title, items, shown }]
  })
}

const list = (words: string[]): string => (words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} or ${words[words.length - 1]}`)

/** "within a mile", or "within 3.4 miles" for a neighborhood that covers more ground. */
export function withinMiles(miles: number | null | undefined): string {
  return miles == null || miles === 1 ? 'within a mile' : `within ${miles} miles`
}

/** "We have no job centers or data centers on record within a mile.", or null. Kinds that couldn't be read aren't in it. */
export function noneLine(data: NearHome): string | null {
  const none = NEAR_KINDS.filter(({ kind }) => data.counts[kind] === 0).map((k) => k.none)
  if (none.length === 0) return null
  return `We have no ${list(none)} on record ${data.scope === 'zip' ? 'in your ZIP code' : withinMiles(data.radius_miles)}.`
}

/** "We couldn’t load food pantries just now.", or null. */
export function unavailableLine(data: NearHome): string | null {
  const gone = NEAR_KINDS.filter(({ kind }) => data.unavailable.includes(kind)).map((k) => k.none)
  return gone.length === 0 ? null : `We couldn’t load ${list(gone)} just now. Please try again in a few minutes.`
}

/** "0.4 miles away". Under a tenth of a mile is "very close": the tenth is as fine as we say. A saved neighborhood is
 *  measured from its middle, so its distances say so. */
export function distanceLabel(miles: number | null | undefined, scope: NearHome['scope'] = 'mile'): string | null {
  if (miles == null) return null
  const middle = scope === 'neighborhood'
  if (miles < 0.1) return middle ? 'In the middle of your neighborhood' : 'Very close'
  return `${miles.toFixed(1)} ${miles === 1 ? 'mile' : 'miles'} ${middle ? 'from the middle' : 'away'}`
}

/** How far away an item is. A decision about a private home is known only by its area, so it has no distance (#5560). */
export function whereLabel(item: NearItem, scope: NearHome['scope'] = 'mile'): string | null {
  return item.location_is_approximate ? 'Approximate location' : distanceLabel(item.distance_miles, scope)
}

/** Directions to a listing's own street address. The reader's location is never in the link. */
export function directionsUrl(item: NearItem): string | null {
  if (item.kind === 'decision' || item.kind === 'data_center' || !item.detail || !/\d/.test(item.detail)) return null
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(item.detail)}`
}

/** A phone link, or null when the listing's number isn't a whole US number. */
export function phoneHref(phone: string | null | undefined): string | null {
  const digits = (phone ?? '').split(/ext|x/i)[0].replace(/\D/g, '').replace(/^1(?=\d{10}$)/, '')
  return digits.length === 10 ? `tel:+1${digits}` : null
}

/** #5562: "Your census tract is 70.02, and your block is 1053.", from a 15-digit block code; null without one. */
export function censusLine(blockGeoid: string | null | undefined): string | null {
  if (!blockGeoid || !/^\d{15}$/.test(blockGeoid)) return null
  const suffix = blockGeoid.slice(9, 11)
  const tract = `${Number(blockGeoid.slice(5, 9))}${suffix === '00' ? '' : `.${suffix}`}`
  return `Your census tract is ${tract}, and your block is ${blockGeoid.slice(11)}.`
}
