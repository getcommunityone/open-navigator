// Home's feed rules (#5532, #5566), kept pure so they are tested: when Home has a feed at all, what it is filtered to, which
// follows feed it, and how the lists are merged. The label and the query both read the same `FeedScope` (web_app/CLAUDE.md,
// scope label rule).
import type { TopicSummary } from '../api/topics'
import type { FollowItem } from '../lib/follows'
import { STATE_CODES } from '../lib/usStates'
import { expandStateName } from './formatters'
import { PLAIN_NAMES } from './plainNames'

export interface FeedPlace {
  stateCode: string
  city: string | null
}

export interface TopicSource {
  kind: 'topic'
  slug: string
  topicId: number
  name: string
}

export interface PlaceSource {
  kind: 'place'
  jurisdictionId: string
  name: string
  /** The reader follows it. False for a town that is only the one they picked. */
  followed: boolean
}

export type FeedSource = TopicSource | PlaceSource

/**
 * What the feed lists (`?feed=`). Absent (`foryou`): the reader's own towns, or, with none, the same as `decided`. `split` is
 * the decisions with a No vote on record; `followed`, on National, the topics the reader follows across the country.
 */
export const FEED_VIEWS = ['foryou', 'decided', 'split', 'latest', 'flags', 'followed'] as const
export type FeedView = (typeof FEED_VIEWS)[number]
export const FEED_PARAM = 'feed'
/** One topic of the short list (`/api/meetings/topics`), and one of the reader's towns, by its record's id. */
export const TOPIC_PARAM = 'topic'
export const TOWN_PARAM = 'town'
const HOME_FEED_PARAMS = [FEED_PARAM, TOPIC_PARAM, TOWN_PARAM]

export function feedView(params: URLSearchParams): FeedView {
  const v = params.get(FEED_PARAM)
  // "Disputed decisions" (`contested`) was the name before #5566; its old links open what replaced it.
  return FEED_VIEWS.find((x) => x === (v === 'contested' ? 'split' : v)) ?? 'foryou'
}

/** The topic button the address carries, by its slug, or null. */
export function feedTopic(params: URLSearchParams): string | null {
  const slug = (params.get(TOPIC_PARAM) ?? '').trim().toLowerCase()
  return /^[a-z]+(?:-[a-z]+)*$/.test(slug) ? slug : null
}

export type FeedScope =
  | { mode: 'following'; sources: FeedSource[] }
  | { mode: 'all'; place: FeedPlace | null }

const isNational = (params: URLSearchParams) => params.get('scope') === 'national'

/** The place the address carries (`?state=&city=`), or null. */
export function addressPlace(params: URLSearchParams): FeedPlace | null {
  if (isNational(params)) return null
  const stateCode = (params.get('state') ?? '').trim().toUpperCase()
  if (!STATE_CODES.includes(stateCode)) return null
  return { stateCode, city: (params.get('city') ?? '').trim() || null }
}

/**
 * The state Home's quotes are held to (#5633): the one in the address, else the reader's own. On National, and with no town
 * known, the whole country.
 */
export const homeState = (params: URLSearchParams, townState: string | null | undefined): string | null =>
  isNational(params) ? null : (addressPlace(params)?.stateCode ?? townState ?? null)

/** Whose speakers "What people are talking about" counts: a town's own governments, a state's, or (both null) the country's. */
export interface Talking {
  state: string | null
  townId: string | null
}

/**
 * Whose speakers the feed's card counts (#5831). National and a state in the address are what they say. Everyone else who has a
 * town gets that town and its own governments, never its state: null, and no card, while its record isn't known (or isn't
 * held). `townId`: the record of the town the list is about. `hasTown`: the address or the reader names one.
 */
export function talkingAbout(params: URLSearchParams, townId: string | null | undefined, hasTown: boolean): Talking | null {
  if (isNational(params)) return { state: null, townId: null }
  const place = addressPlace(params)
  if (place && !place.city) return { state: place.stateCode, townId: null }
  if (townId) return { state: null, townId }
  return place || hasTown ? null : { state: null, townId: null }
}

/**
 * Which Home the reader gets (#5566). `short`: no town known and nothing asked for, so the picture card, what people are
 * talking about, the quotes and the tiles, and no feed. `feed`: a town is known, or the address asks for National, a place or
 * a filter. `wait`: a signed-in reader whose towns are still being read, so neither is drawn and then swapped.
 */
export function homeShape(params: URLSearchParams, reader: { town: boolean; sources: number; pending: boolean }): 'short' | 'feed' | 'wait' {
  if (addressPlace(params) || isNational(params) || HOME_FEED_PARAMS.some((k) => params.get(k))) return 'feed'
  if (reader.town || reader.sources > 0) return 'feed'
  return reader.pending ? 'wait' : 'short'
}

/** One of the reader's own towns, with its record's id: the active one, or the one kept with the account (#5524). */
export interface OwnTown {
  id: string
  label: string
}

/**
 * What the My town tab lists: the reader's own towns, then the topics and places they follow, each once. Reels plays the same
 * towns under the same tab. A leader has no meeting list of their own. `titles` names a topic by its slug and a town by its
 * id ("Atlanta, GA").
 */
export function feedSources(
  follows: readonly FollowItem[],
  topics: readonly TopicSummary[],
  titles: ReadonlyMap<string, string>,
  own: readonly OwnTown[] = [],
): FeedSource[] {
  const places = new Set(follows.filter((f) => f.target_type === 'place').map((f) => f.target_id))
  const out: FeedSource[] = own.map((t) => ({ kind: 'place', jurisdictionId: t.id, name: t.label, followed: places.has(t.id) }))
  for (const f of follows) {
    if (f.target_type === 'topic') {
      const topic = topics.find((t) => t.query_id === f.target_id && (t.status === undefined || t.status === 'active'))
      if (topic) out.push({ kind: 'topic', slug: f.target_id, topicId: topic.topic_id, name: titles.get(f.target_id) ?? topic.name })
    } else if (f.target_type === 'place' && !own.some((t) => t.id === f.target_id)) {
      out.push({ kind: 'place', jurisdictionId: f.target_id, name: titles.get(f.target_id) ?? f.label ?? 'A place you follow', followed: true })
    }
  }
  return out
}

export const placeSources = (sources: readonly FeedSource[]): PlaceSource[] => sources.filter((s): s is PlaceSource => s.kind === 'place')
export const topicSources = (sources: readonly FeedSource[]): TopicSource[] => sources.filter((s): s is TopicSource => s.kind === 'topic')

/** "Atlanta, GA" as a city and its state, for the one list that is asked by name; null for a place whose name has no state. */
export function townParts(name: string): { city: string; stateCode: string } | null {
  const m = /^(.+), ([A-Z]{2})$/.exec(name.trim())
  return m && STATE_CODES.includes(m[2]!) ? { city: m[1]!, stateCode: m[2]! } : null
}

/**
 * What the feed is filtered to. A place or "National" in the address is the reader's explicit filter and wins; else the
 * page opens on the reader's towns, or on the one of them `?town=` names; the National tab, and a reader with neither, see
 * the whole country.
 */
export function feedScope(params: URLSearchParams, sources: FeedSource[]): FeedScope {
  const place = addressPlace(params)
  if (place) return { mode: 'all', place }
  const own = ['foryou', 'split'].includes(feedView(params))
  if (isNational(params) || !own || sources.length === 0) return { mode: 'all', place: null }
  // A reader who follows topics and has no town: a topic button or split votes has no town to be held to.
  if (placeSources(sources).length === 0 && (feedTopic(params) || feedView(params) === 'split')) return { mode: 'all', place: null }
  const town = params.get(TOWN_PARAM)
  const one = placeSources(sources).find((s) => s.jurisdictionId === town)
  return { mode: 'following', sources: one ? [one, ...topicSources(sources)] : sources }
}

/** Which tab the feed is on: the reader's own, National, or neither for a place the address names. */
export function feedTab(scope: FeedScope): 'mine' | 'national' | null {
  if (scope.mode === 'following') return 'mine'
  return scope.place ? null : 'national'
}

/**
 * Why a reader who has a town is looking at the whole country on Home's plain address: the town's record couldn't be read, or
 * we hold none. Null when their own list is shown, or when they asked for National.
 */
export function nationalInstead(params: URLSearchParams, scope: FeedScope, town: { name: string; stateCode: string } | null, failed: boolean): string | null {
  if (!town || scope.mode !== 'all' || scope.place || feedView(params) !== 'foryou' || isNational(params)) return null
  const name = `${town.name}, ${town.stateCode}`
  return failed ? `Meetings for ${name} could not be loaded right now. These are from the whole country.` : `We have no recorded meetings for ${name} yet. These are from the whole country.`
}

/** The filter in effect: the page's own address (no `?feed=`) is the first of them, so one is always marked. */
export function shownView(view: FeedView): Exclude<FeedView, 'foryou'> {
  return view === 'foryou' ? 'decided' : view
}

/**
 * The address of a filter, keeping the place (or National) and the town the feed is held to. A topic and a view are one
 * choice, so each clears the other; another town clears both, as its topics are its own.
 */
export function feedHref(params: URLSearchParams, to: { view?: FeedView; topic?: string; town?: string | null }): string {
  const next = new URLSearchParams()
  for (const key of ['state', 'city', 'scope']) {
    const v = params.get(key)
    // A filter is of the town's list: My block has none.
    if (v && v !== 'block') next.set(key, v)
  }
  // `?feed=decided` is National on its own address, and every filter pressed there stays there.
  if (!next.size && !['foryou', 'split'].includes(feedView(params))) next.set('scope', 'national')
  const town = to.town === undefined ? params.get(TOWN_PARAM) : to.town
  if (town) next.set(TOWN_PARAM, town)
  if (to.topic) next.set(TOPIC_PARAM, to.topic)
  else if (to.view && to.view !== 'foryou' && to.view !== 'decided') next.set(FEED_PARAM, to.view)
  const q = next.toString()
  return q ? `/?${q}` : TOWNS_HREF
}

/**
 * The reader's own towns, asked for (#6054). Home's plain address opens a signed-in reader with a saved neighborhood on My
 * block, so their towns' list needs one of its own.
 */
export const TOWNS_HREF = '/?scope=towns'

/** Home with nothing asked for: no place, no list and no filter. The one address that may open on My block. */
const isPlainHome = (params: URLSearchParams) => ['state', 'city', 'scope', ...HOME_FEED_PARAMS].every((k) => !params.get(k))

/**
 * The address as a signed-out reader gets it (owner, 2027-01-02, #6101): My block is only for a reader who is signed in, so its
 * own address reads as Home's plain one. They can be on it because they just signed out there.
 */
export function withoutBlock(params: URLSearchParams): URLSearchParams {
  if (!isBlock(params)) return params
  const next = new URLSearchParams(params)
  next.delete('scope')
  return next
}

/** Whether My block may be the list on show, so the saved area is worth reading: asked for, or on Home's plain address. */
export const mayBeBlock = (params: URLSearchParams, townPicked: boolean) => isBlock(params) || (isPlainHome(params) && !townPicked)

/**
 * Whether My block is the list on show (#6054). Asked for, it is (signed out, `withoutBlock` has taken that away). On Home's plain address it is for a signed-in reader,
 * and while their saved area is read, so their towns never flash first. With no neighborhood saved, or when it can't be read,
 * they get their towns. `townPicked`: a town was just picked in the header, and it is that town's list they asked for.
 */
export function showsBlock(params: URLSearchParams, o: { signedIn: boolean; townPicked: boolean; area: { isError: boolean; data?: { following: boolean } } }): boolean {
  return isBlock(params) || (mayBeBlock(params, o.townPicked) && o.signedIn && !o.area.isError && o.area.data?.following !== false)
}

/** "My block" (#5624). The address says only which list is on, never where the reader lives. */
export const BLOCK_HREF = '/?scope=block'
export const isBlock = (params: URLSearchParams) => params.get('scope') === 'block'

/** National, on purpose. */
export const NATIONAL_HREF = '/?scope=national'

/** The words that name the scope in effect. */
export function feedScopeLabel(scope: FeedScope): string {
  if (scope.mode === 'following') {
    const places = placeSources(scope.sources)
    const names = (places.length ? places : scope.sources).map((s) => s.name)
    const list = names.length > 3 ? [...names.slice(0, 2), `${names.length - 2} more`] : names
    // With no town, the topics are followed across the country, and the label says so.
    return places.length ? list.join(' · ') : `${list.join(' · ')} · National`
  }
  if (!scope.place) return 'National'
  const { city, stateCode } = scope.place
  return city ? `${city}, ${stateCode}` : expandStateName(stateCode)
}

const inSentence = (label: string) => label.charAt(0).toLowerCase() + label.slice(1)

/** What the list holds, before the scope: "Recent decisions", "The latest on housing and zoning". */
export function feedWhat(view: Exclude<FeedView, 'foryou'>, topicLabel: string | null): string {
  if (topicLabel) return `The latest on ${inSentence(topicLabel)}`
  return { decided: 'Recent decisions', split: SPLIT_VOTES, latest: PLAIN_NAMES.latest, flags: PLAIN_NAMES.closerLook, followed: 'Topics you follow' }[view]
}

export const SPLIT_VOTES = 'Split votes'

export interface Dated {
  key: string
  /** ISO yyyy-mm-dd, or null. */
  date: string | null
  /** The recording, by which one meeting is known whatever list it came from. */
  videoId?: string | null
}

/**
 * Several lists as one, newest first, one entry per meeting: when two lists hold it, the first list's. Each list holds its own
 * newest `limit`, so the first `limit` of the merge are the newest of everything.
 */
export function mergeFeed<T extends Dated>(lists: readonly (readonly T[])[], limit: number): T[] {
  const seen = new Set<string>()
  const id = (item: T) => item.videoId || item.key
  return lists
    .flat()
    .sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''))
    .filter((item) => !seen.has(id(item)) && Boolean(seen.add(id(item))))
    .slice(0, limit)
}
