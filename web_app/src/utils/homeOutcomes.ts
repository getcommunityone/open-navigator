// The home page's story -> outcomes strip (#1302): its cards and where each one opens.

/** The list a card counts (#2594); `outcomeCardHref` turns it into the story screen that lists it. */
export type OutcomeList = 'upcoming' | 'meetings' | 'votes' | 'bills' | 'ballot' | 'news' | 'locations'

export interface OutcomeCard {
  key: string
  eyebrow: string
  /** The one real number, or null while loading (`pending`) or when there is none (a dash, never a stand-in). */
  value: number | null
  line: string
  /** #3687: the number is still on its way (a bar), which is not the same as having none ("—"). */
  pending?: boolean
  /** The list the card counts, opened on the story at the same place. */
  screen: OutcomeList
  /** The first, most prominent card. */
  lead?: boolean
  /** A county's row: never a link, whatever its number (#3068). */
  plain?: boolean
  /** #3316: which block the row sits in: "What happens next" (still ahead) or "So far" (already happened). */
  group: 'next' | 'past'
  /** #3316: the row's reading when it is two numbers ("3 · 2"), in place of `value`; `value` still decides the link. */
  display?: string
  /** #3481: the past rows' split, so the compact row can say "3 state bills passed, 2 failed". */
  passed?: number | null
  failed?: number | null
}

const plural = (n: number | null | undefined, one: string, many: string) => (n === 1 ? one : many)

/** #2633: a card whose source was never built for the topic says so; it never prints 0, which would read as a fact. */
export const NOT_TRACKED = 'Not tracked for this topic yet.'

/** Statewide ballot measures have no national figure: the row asks for a state instead of showing "—" (release review 2026-12-18). */
export const BALLOT_NEEDS_STATE = 'Statewide measures are by state. Pick a state to see them.'

/** A ballot row on the national map, with no figure because the measures are by state. */
export function ballotNeedsState(c: Pick<OutcomeCard, 'key' | 'value' | 'line'>): boolean {
  return (c.key === 'ballot' || c.key === 'ballot-past') && c.value == null && c.line === BALLOT_NEEDS_STATE
}

/** #3497: the words a row reads when the topic has no source for it ("No votes tracked yet"), never a bare "—". */
const NOT_TRACKED_ROW: Record<string, string> = {
  upcoming: 'No upcoming meetings tracked yet',
  votes: 'No votes tracked yet',
  bills: 'No pending state bills tracked yet',
  'bills-past': 'No state bill results tracked yet',
  ballot: 'No ballot measures ahead tracked yet',
  'ballot-past': 'No past ballot measures tracked yet',
  news: 'No news stories tracked yet',
}

/**
 * #3481: the compact row's number and the phrase after it, so the two read together: "36 votes", "1 state bill pending",
 * "3 state bills passed, 2 failed". A row still loading or unavailable keeps "—" and the plural words.
 */
export function kpiRowReading(c: OutcomeCard): { num: string; label: string } {
  // #3497: a row the topic has no source for says so in words, with no number ("No votes tracked yet").
  if (c.line === NOT_TRACKED && c.value == null) return { num: '', label: NOT_TRACKED_ROW[c.key] ?? `No ${c.eyebrow.toLowerCase()} tracked yet` }
  if (ballotNeedsState(c)) return { num: '', label: c.key === 'ballot' ? 'Ballot measures ahead: pick a state' : 'Past ballot measures: pick a state' }
  const n = c.value
  const num = n == null ? '\u2014' : n.toLocaleString('en-US')
  switch (c.key) {
    case 'upcoming':
      return { num, label: plural(n, 'meeting coming up', 'meetings coming up') }
    case 'votes':
      return { num, label: plural(n, 'vote', 'votes') }
    case 'bills':
      return { num, label: plural(n, 'state bill pending', 'state bills pending') }
    case 'bills-past': {
      if (n == null || c.passed == null) return { num, label: 'state bills passed or failed' }
      return { num: c.passed.toLocaleString('en-US'), label: `${plural(c.passed, 'state bill', 'state bills')} passed, ${(c.failed ?? 0).toLocaleString('en-US')} failed` }
    }
    case 'ballot':
      return { num, label: plural(n, 'ballot measure ahead', 'ballot measures ahead') }
    case 'ballot-past':
      return { num, label: plural(n, 'past ballot measure', 'past ballot measures') }
    case 'news':
      return { num, label: plural(n, 'news story', 'news stories') }
    case 'locations':
      return c.eyebrow === 'Cameras' ? { num, label: plural(n, 'camera', 'cameras') } : { num, label: plural(n, 'data center site', 'data center sites') }
    default:
      return { num: n == null ? '\u2014' : (c.display ?? n.toLocaleString('en-US')), label: c.eyebrow }
  }
}

export interface PastSplit {
  /** Passed + failed (or the measures that are past); null when the status isn't served. */
  value: number | null
  /** "3 · 2" for passed · failed, or null with the value. */
  display: string | null
  passed: number | null
  failed: number | null
}

const num = (n: unknown): number | null => (typeof n === 'number' && Number.isFinite(n) ? n : null)

/**
 * #3316: bills that are over, from the outcomes chain's status counts: `enacted` passed, `failed` failed. Pending and
 * passed-one-chamber bills are still ahead and never counted here. The API leaves out a status with no bills, so once
 * status counts are served a missing `enacted` or `failed` is 0. No status counts served: "—", never a guess.
 */
export function pastBills(byStatus: Partial<Record<string, number>> | null | undefined): PastSplit {
  const passed = num(byStatus?.enacted)
  const failed = num(byStatus?.failed)
  if (!byStatus) return { value: null, display: null, passed: null, failed: null }
  const p = passed ?? 0
  const f = failed ?? 0
  return { value: p + f, display: `${p} \u00b7 ${f}`, passed: p, failed: f }
}

/** #3316: ballot measures whose election is ahead (`counts.upcoming`); null when the counts aren't served. */
export function upcomingMeasures(counts: Partial<Record<string, number>> | null | undefined): number | null {
  return num(counts?.upcoming)
}

/**
 * #3316: measures already decided, with their result: "1 passed · 0 failed", plus the ones whose result isn't loaded yet.
 * `value` is passed + failed; the ones with no result loaded are `notLoaded`, named in the row's sentence. Null when the counts aren't served.
 */
export function pastMeasures(counts: Partial<Record<string, number>> | null | undefined): PastSplit & { notLoaded: number } {
  const passed = num(counts?.passed)
  const failed = num(counts?.failed)
  const nl = num(counts?.result_not_loaded)
  if (!counts || (passed == null && failed == null && nl == null)) return { value: null, display: null, passed: null, failed: null, notLoaded: 0 }
  const p = passed ?? 0
  const f = failed ?? 0
  const n = nl ?? 0
  return { value: p + f, display: `${p} \u00b7 ${f}`, passed: p, failed: f, notLoaded: n }
}

/** Only the Data Center Story is drawn on its own page; every other topic is a topic story (App.tsx, #1133). */
const isDataCenterStory = (topic: string) => topic === 'data-centers'

/**
 * #2594: the story screen that lists what a card counts, or null where the story has no such list (the Data Center Story has
 * no ballot screen; the sites are the map's own layer, never a page). News is the Overview's "In the news" block.
 */
function listScreen(topic: string, list: OutcomeList): { screen: string; hash?: string } | null {
  const dc = isDataCenterStory(topic)
  switch (list) {
    case 'meetings':
      return { screen: dc ? 'meetings' : 'said' }
    case 'votes':
      return { screen: 'outcomes' }
    case 'upcoming':
      return { screen: 'upcoming' }
    case 'bills':
      // The Data Center Story lists its open bills on its Coming up screen; topic stories have a State bills screen.
      return { screen: dc ? 'upcoming' : 'bills' }
    case 'ballot':
      return dc ? null : { screen: 'ballot' }
    case 'news':
      return { screen: 'overview', hash: 'news' }
    case 'locations':
      return null
  }
}

/** `/stories/<topic>?state=GA&city=…&screen=said`: the story at the home page's place, on the screen listing what a card counts. */
export function outcomeCardHref(topic: string, scope: { stateCode: string | null; city: string | null }, list: OutcomeList): string | null {
  const target = listScreen(topic, list)
  if (!target) return null
  const q = new URLSearchParams()
  if (scope.stateCode) q.set('state', scope.stateCode)
  if (scope.stateCode && scope.city) q.set('city', scope.city)
  q.set('screen', target.screen)
  return `/stories/${encodeURIComponent(topic)}?${q.toString()}${target.hash ? `#${target.hash}` : ''}`
}

/** #2594: a card links only when it counts something real: 0 or "—" (loading, unavailable) is plain text. */
export function rowIsLink(card: Pick<OutcomeCard, 'value' | 'plain'>): boolean {
  return !card.plain && card.value != null && card.value > 0
}
