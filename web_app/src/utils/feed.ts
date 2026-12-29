// The home feed's rules, kept pure so they are tested: what the feed is filtered to, which follows feed it, and how the
// followed lists are merged. The label and the query both read the same `FeedScope` (web_app/CLAUDE.md, scope label rule).
import type { TopicSummary } from '../api/topics'
import type { FollowItem } from '../lib/follows'
import { STATE_CODES } from '../lib/usStates'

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
}

export type FeedSource = TopicSource | PlaceSource

/**
 * What the feed lists (`?feed=`). Absent (`foryou`): the reader's own towns and what they follow, or, with none, the same as
 * `decided`. The other four are the National tab's filters.
 */
export const FEED_VIEWS = ['foryou', 'decided', 'latest', 'contested', 'flags'] as const
export type FeedView = (typeof FEED_VIEWS)[number]
export const FEED_PARAM = 'feed'

export function feedView(params: URLSearchParams): FeedView {
  const v = params.get(FEED_PARAM)
  return FEED_VIEWS.find((x) => x === v) ?? 'foryou'
}

export type FeedScope =
  | { mode: 'following'; sources: FeedSource[] }
  | { mode: 'all'; place: FeedPlace | null }

/** The place the address carries (`?state=&city=`), or null. */
export function addressPlace(params: URLSearchParams): FeedPlace | null {
  if (params.get('scope') === 'national') return null
  const stateCode = (params.get('state') ?? '').trim().toUpperCase()
  if (!STATE_CODES.includes(stateCode)) return null
  return { stateCode, city: (params.get('city') ?? '').trim() || null }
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
  const out: FeedSource[] = own.map((t) => ({ kind: 'place', jurisdictionId: t.id, name: t.label }))
  for (const f of follows) {
    if (f.target_type === 'topic') {
      const topic = topics.find((t) => t.query_id === f.target_id && (t.status === undefined || t.status === 'active'))
      if (topic) out.push({ kind: 'topic', slug: f.target_id, topicId: topic.topic_id, name: titles.get(f.target_id) ?? topic.name })
    } else if (f.target_type === 'place' && !own.some((t) => t.id === f.target_id)) {
      out.push({ kind: 'place', jurisdictionId: f.target_id, name: titles.get(f.target_id) ?? f.label ?? 'A place you follow' })
    }
  }
  return out
}

/**
 * What the feed is filtered to. A place or "National" in the address is the reader's explicit filter and wins; else the
 * page opens on the reader's towns and follows; the National tab, and a reader with neither, see the whole country.
 */
export function feedScope(params: URLSearchParams, sources: FeedSource[]): FeedScope {
  const place = addressPlace(params)
  if (place) return { mode: 'all', place }
  const national = params.get('scope') === 'national'
  if (!national && feedView(params) === 'foryou' && sources.length > 0) return { mode: 'following', sources }
  return { mode: 'all', place: null }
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
  if (!town || scope.mode !== 'all' || scope.place || feedView(params) !== 'foryou' || params.get('scope') === 'national') return null
  const name = `${town.name}, ${town.stateCode}`
  return failed ? `Meetings for ${name} could not be loaded right now. These are from the whole country.` : `We have no recorded meetings for ${name} yet. These are from the whole country.`
}

/** The filter in effect: the page's own address (no `?feed=`) is one of the filters too, so one is always marked. */
export function shownView(view: FeedView, scope: FeedScope): Exclude<FeedView, 'foryou'> | 'foryou' {
  if (scope.mode === 'following') return 'foryou'
  // A place's list is simply its newest meetings; nationally the page opens on the meetings with decisions (#5343).
  if (scope.place) return view === 'foryou' || view === 'decided' ? 'latest' : view
  return view === 'foryou' ? 'decided' : view
}

/** The address of a filter, keeping the place (and National) the feed already carries. */
export function feedViewHref(params: URLSearchParams, view: FeedView): string {
  const next = new URLSearchParams()
  for (const key of ['state', 'city', 'scope']) {
    const v = params.get(key)
    if (v) next.set(key, v)
  }
  if (view !== 'foryou') next.set(FEED_PARAM, view)
  const q = next.toString()
  return q ? `/?${q}` : '/'
}

/** The words that name the filter in effect. */
export function feedScopeLabel(scope: FeedScope): string {
  if (scope.mode === 'following') return scope.sources.map((s) => s.name).join(' · ')
  if (!scope.place) return 'National'
  return scope.place.city ? `${scope.place.city}, ${scope.place.stateCode}` : scope.place.stateCode
}

export interface Dated {
  key: string
  /** ISO yyyy-mm-dd, or null. */
  date: string | null
}

/**
 * Several followed lists as one, newest first, one entry per meeting. Each list holds its own newest `limit`, so the
 * first `limit` of the merge are the newest of everything followed.
 */
export function mergeFeed<T extends Dated>(lists: readonly (readonly T[])[], limit: number): T[] {
  const seen = new Set<string>()
  return lists
    .flat()
    .sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''))
    .filter((item) => !seen.has(item.key) && Boolean(seen.add(item.key)))
    .slice(0, limit)
}
