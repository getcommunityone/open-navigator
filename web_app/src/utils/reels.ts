// What a reel is, kept pure so it is tested: a clip of a decision, or of the minute a topic is said most (#5698), as
// `GET /api/reels` serves it, and what a swipe means.
// Nothing is estimated: a value the record lacks stays null.
import type { ReelClip, ReelLevel, ReelLevelTotal, ReelTopic } from '../api/reels'
import { isSafeMediaUrl } from '../components/reels/fileReelPlayer'
import { meetingPageHref } from '../lib/meetingHref'
import { vimeoEmbedUrl } from '../lib/vimeoEmbed'
import { plainTownName } from './myTowns'
import { STATE_FIPS_TO_CODE } from './stateFips'

export const MIN_CLIP_SECONDS = 15
export const MAX_CLIP_SECONDS = 60
/** Plain neutral labels for the five viral discovery categories (#5959). No priority weights are shown on the site. */
export const VIRAL_CATEGORY_LABEL: Record<string, string> = {
  challenging_officials: 'Residents challenging officials',
  development_projects: 'Development projects',
  humor_unusual: 'Unusual public comments',
  taxes_spending_salaries: 'Taxes, spending and salaries',
  meeting_confrontations: 'Meeting confrontations',
}

/** Compact view label from a verified view count (floors so "+" never overstates the count). Null when missing or < 1,000. */
export function formatViralViews(count: number | null | undefined): string | null {
  if (count == null || !Number.isFinite(count) || count < 1000) return null
  if (count >= 1_000_000) {
    const m = Math.floor(count / 100_000) / 10
    return `${Number.isInteger(m) ? m : m.toFixed(1)}M+ views`
  }
  const k = Math.floor(count / 1_000)
  return `${k}K+ views`
}

/** Badge copy for one viral clip: "Viral · 1.3M+ views", "Viral · 402K+ views", or "Viral" when uncounted. */
export function viralBadgeLabel(count: number | null | undefined): string {
  const views = formatViralViews(count)
  return views ? `Viral · ${views}` : 'Viral'
}
/** A computer: the whole meeting is beside the clip, and the Topic map has its timeline in view. */
export const REELS_WIDE = '(min-width: 1024px)'

export interface Reel {
  /** The clip's `reel_id`. A decision clip's is the decision's id. */
  id: string
  /** A decision on record, or the minute of a recording where a topic is said most. */
  kind: ReelClip['kind']
  /** Null when the recording has no meeting page. */
  meetingId: number | null
  videoId: string
  /** 'youtube' embed, 'file' HTML5 video (#5702), or 'vimeo' embed (#5959). */
  player: 'youtube' | 'file' | 'vimeo'
  /** Direct http(s) media URL for 'file' or 'vimeo' clips; null for 'youtube' clips. */
  mediaUrl: string | null
  /** Seconds to add to `start` and `end` to get the same moment in `mediaUrl`; 0 when left out (#6010). */
  mediaOffset?: number
  start: number
  end: number
  headline: string
  outcome: string | null
  voteYes: number | null
  voteNo: number | null
  /** The decision's theme as the record has it, which `?theme=` filters by. */
  theme: string | null
  /** The AI's sentence on what was decided, as the decision's own page shows it. */
  summary: string | null
  jurisdictionId: string | null
  stateCode: string | null
  townName: string | null
  /** "Town, ST"; empty when the record has neither. */
  place: string
  bodyName: string | null
  date: string | null
  topics: ReelTopic[]
  /** How often the topic is said in the clip; null on a decision clip. */
  topicMentions: number | null
  /** Our phrases for the topic that are said in the clip. */
  matchedPhrases: string[]
  /** Discovery category slug for viral clips (#5959). */
  viralCategory?: string | null
  /** Reported view count on the linked viral post when verified (#5959). */
  viralViewCount?: number | null
  /** URL of the viral post or coverage backing the view count (#5959). */
  viralSourceUrl?: string | null
  /** Date the view count and segment were checked (#5959). */
  viralCheckedDate?: string | null
  /** One side's full statement on a decision: its side, and the id it shares with the other's (#6095). */
  pairId?: string | null
  side?: ReelClip['side']
  sideLabel?: string | null
  /** The day it was decided; null when we found no vote. */
  decidedDate?: string | null
  meetingUrl: string
  /** Null on a topic or viral clip, which is not a decision. */
  decisionUrl: string | null
}

const YT_ID = /^[A-Za-z0-9_-]{11}$/

/** A served clip as a reel. Null when it can't be played: the API already holds both rules, this is a second check. */
export function reelFromClip(clip: ReelClip): Reel | null {
  const start = Math.floor(clip.start_seconds)
  // It plays on to where the discussion ends, when the list says where (#5900); else to the second it was cut at.
  const end = Math.floor(Math.max(clip.end_seconds, clip.discussion_end_seconds ?? 0))
  const player: Reel['player'] = clip.player === 'file' ? 'file' : clip.player === 'vimeo' ? 'vimeo' : 'youtube'
  const mediaUrl = player === 'file'
    ? (isSafeMediaUrl(clip.media_url) ? clip.media_url! : null)
    : player === 'vimeo'
      ? (vimeoEmbedUrl(clip.media_url, start) ? clip.media_url! : null)
      : null
  if (end - start < MIN_CLIP_SECONDS) return null
  if (player === 'youtube' && !YT_ID.test(clip.video_id)) return null
  if ((player === 'file' || player === 'vimeo') && (!mediaUrl || !clip.video_id)) return null
  const townName = clip.jurisdiction_name?.replace(/\s+(city|town|village|borough|township|municipality|cdp)$/, '') || null
  // Topic and viral clips are not decisions: whatever they came with, they have no outcome, vote, theme or decision sentence.
  const decision = clip.kind === 'decision' ? clip : null
  // A side clip has the decision's result and vote, but no record of ours to open.
  const decided = clip.kind === 'side' ? clip : decision
  const meetingId = clip.event_meeting_id ?? null
  const meetingUrl = meetingId === null ? meetingPageHref({ videoId: clip.platform_meeting_id ? `platform:${clip.platform_meeting_id}` : clip.video_id, startSeconds: start }) : `/meetings/${meetingId}?t=${start}`
  if (!meetingUrl) return null
  return {
    id: clip.reel_id,
    kind: clip.kind,
    meetingId,
    videoId: clip.video_id,
    player,
    mediaUrl,
    ...(player === 'file' && clip.media_offset_seconds ? { mediaOffset: clip.media_offset_seconds } : {}),
    start,
    end,
    headline: clip.headline,
    outcome: decided?.outcome ?? null,
    voteYes: decided?.vote_yes ?? null,
    voteNo: decided?.vote_no ?? null,
    theme: decision?.theme ?? null,
    summary: decision?.summary ?? null,
    jurisdictionId: clip.jurisdiction_id ?? null,
    stateCode: clip.state_code ?? null,
    townName,
    place: [townName, clip.state_code].filter(Boolean).join(', '),
    bodyName: clip.body_name ?? null,
    date: clip.meeting_date ?? null,
    topics: clip.topics ?? [],
    topicMentions: clip.topic_mentions ?? null,
    matchedPhrases: clip.matched_phrases ?? [],
    viralCategory: clip.viral_category ?? null,
    viralViewCount: clip.viral_view_count ?? null,
    viralSourceUrl: clip.viral_source_url ?? null,
    viralCheckedDate: clip.viral_checked_date ?? null,
    ...(clip.kind === 'side' ? { pairId: clip.pair_id, side: clip.side, sideLabel: clip.side_label, decidedDate: clip.decided_date } : {}),
    meetingUrl,
    decisionUrl: decision?.event_decision_id ? `/decisions/${encodeURIComponent(decision.event_decision_id)}` : null,
  }
}

/** How often a topic clip says its topic, from the record's own count; null without one. */
export function topicSaid({ topicMentions: n, matchedPhrases }: Pick<Reel, 'topicMentions' | 'matchedPhrases'>): string | null {
  if (!n) return null
  const times = `${n.toLocaleString('en-US')} ${n === 1 ? 'time' : 'times'}`
  const [first, second] = matchedPhrases
  if (!first) return `The topic comes up ${times} in this clip`
  return second ? `The topic comes up ${times} in this clip, including “${first}”` : `“${first}” said ${times} in this clip`
}

/**
 * The clip Next goes to from one side of a decision: the other side (#6095). Null once the reader has just come from it, so
 * the two never go round in a circle, and for a clip that isn't a side.
 */
export function otherSideOf(reel: Reel | undefined, clips: readonly Reel[], before: Reel | undefined, skipped: readonly string[]): Reel | null {
  if (!reel?.pairId) return null
  const other = clips.find((c) => c.pairId === reel.pairId && c.side !== reel.side)
  return other && other.id !== before?.id && !skipped.includes(other.id) ? other : null
}

/** "Dec 15, 2026" on a clip. */
export const CLIP_DATE: Intl.DateTimeFormatOptions = { month: 'short', day: 'numeric', year: 'numeric' }

/** "4–1", only when the record has both counts. */
export function voteTally(yes: number | null, no: number | null): string | null {
  return typeof yes === 'number' && typeof no === 'number' ? `${yes}–${no}` : null
}

/** One list after another, so no followed town or topic fills the top; a clip is taken once. */
export function interleave(lists: readonly (readonly Reel[])[]): Reel[] {
  const out: Reel[] = []
  const seen = new Set<string>()
  const longest = Math.max(0, ...lists.map((l) => l.length))
  for (let i = 0; i < longest; i++) {
    for (const list of lists) {
      const r = list[i]
      if (r && !seen.has(r.id)) {
        seen.add(r.id)
        out.push(r)
      }
    }
  }
  return out
}

/**
 * The clips Reels plays, in order: skipped ones left out, and a clip the reader opened by its link first. The linked clip
 * is kept even if it was skipped earlier in the visit: they asked for it (#5487).
 */
export function shownReels(reels: readonly Reel[], skipped: readonly string[], linked: string | null): Reel[] {
  const kept = reels.filter((r) => r.id === linked || !skipped.includes(r.id))
  return linked ? [...kept.filter((r) => r.id === linked), ...kept.filter((r) => r.id !== linked)] : kept
}

/** A clip the reader chose in the Topic map, and the clip they were on when they chose it. */
export interface PickedReel {
  reel: Reel
  after: string
}

/** The list with each chosen clip right after the one the reader was on, so Prev goes back to where they were (#5525). */
export function withPicked(reels: readonly Reel[], picked: readonly PickedReel[]): Reel[] {
  let out = [...reels]
  for (const { reel, after } of picked) {
    if (reel.id === after) continue
    out = out.filter((r) => r.id !== reel.id)
    const at = out.findIndex((r) => r.id === after)
    out.splice(at < 0 ? out.length : at + 1, 0, reel)
  }
  return out
}

/**
 * The clips in the order they play: the linked one first, then each moment chosen in the Topic map after the clip it was
 * chosen from. Skipped clips are taken out last, so skipping a clip never moves the moments chosen from it.
 */
export function playOrder(reels: readonly Reel[], picked: readonly PickedReel[], skipped: readonly string[], linked: string | null): Reel[] {
  return withPicked(shownReels(reels, [], linked), picked).filter((r) => r.id === linked || !skipped.includes(r.id))
}

/** A clip with no meeting on record is a meeting of its own. */
const meetingOf = (r: Pick<Reel, 'id' | 'meetingId'>) => (r.meetingId === null ? r.id : r.meetingId)

/** Where the next meeting starts: the first clip further on from a meeting not already met in the list; -1 when none is loaded. */
export function nextMeetingAt(shown: readonly Pick<Reel, 'id' | 'meetingId'>[], at: number): number {
  const met = new Set(shown.slice(0, at + 1).map(meetingOf))
  return shown.findIndex((r, i) => i > at && !met.has(meetingOf(r)))
}

/** The nearest clip back that is from another meeting than the one at `at`; -1 when there is none. */
export function previousMeetingAt(shown: readonly Pick<Reel, 'id' | 'meetingId'>[], at: number): number {
  const here = shown[at]
  for (let i = Math.min(at, shown.length) - 1; i >= 0; i--) if (!here || meetingOf(shown[i]!) !== meetingOf(here)) return i
  return -1
}

/**
 * Where going up or down to a meeting lands: the clip the reader left there, when it is on the same side of this one as the
 * meeting is; else `index`, the meeting's nearest clip. -1 when there is no meeting that way. Landing on the other side would
 * send "Meeting before" forward, and two presses round in a circle.
 */
export function landingAt(shown: readonly Pick<Reel, 'id' | 'meetingId'>[], at: number, index: number, wasAt: Readonly<Record<number, string>>): number {
  if (index < 0) return -1
  const meeting = shown[index]?.meetingId
  const left = meeting == null ? -1 : shown.findIndex((r) => r.id === wasAt[meeting])
  return left >= 0 && (left - at) * (index - at) > 0 ? left : index
}

/** The offset of the feed's next page; undefined once `total` is reached. A page may hold fewer than `limit` clips. */
export function nextOffset({ offset, limit, total }: { offset: number; limit: number; total: number }): number | undefined {
  return offset + limit < total ? offset + limit : undefined
}

export type FollowStep = { kind: 'follow'; placeId: string; townName: string } | { kind: 'prompt'; placeId: string; townName: string } | { kind: 'next' }

/**
 * What Follow on a clip (or a right swipe) does: follow the clip's town, ask a signed-out reader to sign in, or just move on
 * (no town on the record, or already followed).
 */
export function followStep(reel: Pick<Reel, 'jurisdictionId' | 'townName'>, signedIn: boolean, followed: ReadonlySet<string>): FollowStep {
  const { jurisdictionId: placeId, townName } = reel
  if (!placeId || !townName) return { kind: 'next' }
  if (!signedIn) return { kind: 'prompt', placeId, townName }
  return followed.has(placeId) ? { kind: 'next' } : { kind: 'follow', placeId, townName }
}

/**
 * "3 of 2,325": the clip's place in the list as it plays, skipped clips counted, so a number is never used twice. Null
 * while the total isn't known, or for a list with no total of its own (My town).
 */
export function positionLabel(position: number, total: number | null): string | null {
  if (!total || position < 1 || position > total) return null
  return `${position.toLocaleString('en-US')} of ${total.toLocaleString('en-US')}`
}

/** The tab of the reader's own clips (#5520): one town, two or more, or only topics. */
export function reelsTabLabel(places: number, topics: number): 'My town' | 'My towns' | 'My topics' {
  if (places > 1) return 'My towns'
  return places === 0 && topics > 0 ? 'My topics' : 'My town'
}

/**
 * What fills that tab: the reader's own towns first (the active one, then the account's), then every place and topic they
 * follow, each once. A followed state is left out: clips are filed under towns, so asking for it by id finds none (#5637).
 */
export function myReelSources<T extends { target_type: string; target_id: string; place_type?: string | null }>(
  ownTownIds: readonly string[],
  follows: readonly T[],
): { target_type: 'place' | 'topic'; target_id: string }[] {
  const all = [
    ...ownTownIds.map((id) => ({ target_type: 'place', target_id: id })),
    ...follows.filter((f) => (f.target_type === 'place' && f.place_type !== 'state') || f.target_type === 'topic'),
  ]
  const seen = new Set<string>()
  return all.flatMap(({ target_type, target_id }) => {
    const key = `${target_type}:${target_id}`
    if (seen.has(key)) return []
    seen.add(key)
    return [{ target_type: target_type as 'place' | 'topic', target_id }]
  })
}

/** A place the reader's own clips come from. `name`: "Mobile, AL", null when its record gives none. */
export interface ReelPlace {
  id: string
  name: string | null
  town: boolean
}

const TOWN_PLACE_TYPES = ['city', 'town', 'county']

/** The places in the reader's own list (selected town first, then followed places), with what the labels call them (#5637). */
export function reelPlaces(
  ownTowns: readonly { id: string; label: string }[],
  follows: readonly { target_type: string; target_id: string; label?: string | null; place_type?: string | null }[],
): ReelPlace[] {
  return myReelSources(ownTowns.map((t) => t.id), follows)
    .filter((s) => s.target_type === 'place')
    .map(({ target_id: id }) => {
      const own = ownTowns.find((t) => t.id === id)
      if (own) return { id, name: own.label, town: true }
      const followed = follows.find((f) => f.target_type === 'place' && f.target_id === id)
      const state = STATE_FIPS_TO_CODE[/(\d{2})\d{3,8}$/.exec(id)?.[1] ?? '']
      const label = followed?.label ? plainTownName(followed.label) : null
      return { id, name: label && [label, state].filter(Boolean).join(', '), town: TOWN_PLACE_TYPES.includes(followed?.place_type ?? '') }
    })
}

/** "Tuscaloosa, AL", or "your 3 towns"; "places" when one of them isn't a town, such as a school district. */
export function placesName(places: readonly ReelPlace[]): string {
  if (places.length === 1) return places[0]!.name ?? 'a place you follow'
  return `your ${places.length} ${places.every((p) => p.town) ? 'towns' : 'places'}`
}

/**
 * Said over everyone's clips when the reader's own list, opened by default, has none (#5637). A reader with a town has no
 * National tab, so to them these are "from everywhere".
 */
export function ownEmptyNote(places: readonly ReelPlace[], topics: number, hasTown: boolean): string {
  const from = topics === 0 ? `from ${placesName(places)}` : places.length === 0 ? 'on your topics' : 'from your towns and topics'
  return `No clips ${from} yet. ${hasTown ? 'These are from everywhere.' : 'Showing National.'}`
}

/**
 * The words in the tabs' place for a reader with a town, on their own list: the town's name, or "My towns" with two or more,
 * with the followed places that aren't towns and the followed topics said too, since their clips play there. `town` names it
 * until the list's own places are known.
 */
export function ownScopeWords(places: readonly ReelPlace[], topics: number, town: string): string {
  if (places.length === 0 && topics > 0) return 'My topics'
  const towns = places.filter((p) => p.town)
  const others = places.length > towns.length
  if (towns.length > 1) return others && topics > 0 ? 'My towns, places and topics' : others ? 'My towns and places' : topics > 0 ? 'My towns and topics' : 'My towns'
  const more = [others && 'places', topics > 0 && 'topics'].filter(Boolean).join(' and ')
  return `${towns[0]?.name ?? town}${more ? ` and your ${more}` : ''}`
}

/** Why there is no clip to show, once loading is over. A failed load is said before "you skipped every clip". */
export function emptyReelsText(s: { followingTab: boolean; followsFailed: boolean; sources: number; loaded: number; failed: boolean }): string {
  const couldNot = 'Clips could not be loaded right now.'
  if (s.followingTab && s.followsFailed) return couldNot
  if (s.followingTab && s.sources === 0) return 'Choose your town, or follow one, to fill this tab.'
  if (s.failed) return couldNot
  if (s.loaded > 0) return 'You skipped every clip here.'
  return s.followingTab ? 'No clips yet from your towns and topics.' : 'No clips to show yet.'
}

export type Swipe = 'follow' | 'skip' | 'next' | 'previous' | 'nextMeeting' | 'previousMeeting' | null

/** Left is the next clip, right the one before; up is the next meeting, down the one before. A short drag does nothing. */
export function swipeAction(dx: number, dy: number, threshold = 80): Swipe {
  if (Math.max(Math.abs(dx), Math.abs(dy)) < threshold) return null
  if (Math.abs(dx) > Math.abs(dy)) return dx < 0 ? 'next' : 'previous'
  return dy < 0 ? 'nextMeeting' : 'previousMeeting'
}

/** Reader's Census block / block group carried in router state from /near-home (never in URL, analytics, or storage). */
export interface NearBlockFilter {
  block?: string
  blockGroup?: string
  place?: string
  placeName?: string
  /** The area the reader picked; left out, the narrowest with a clip. */
  level?: ReelLevel
  /** The neighborhood kept with the reader's account, not a one-time look: it goes when they sign out (#6101). */
  saved?: true
}

const LEVELS: readonly string[] = ['block', 'block_group', 'tract', 'zip', 'place'] satisfies ReelLevel[]
const BLOCK_RE = /^\d{15}$/
const BLOCK_GROUP_RE = /^\d{12}$/

/**
 * Extract a valid near-block filter from React Router location state, or null. The history step outlives a sign-out, so signed
 * out the account's own neighborhood is not read from it (#6101).
 */
export function parseNearBlockState(state: unknown, signedIn: boolean): NearBlockFilter | null {
  if (!state || typeof state !== 'object' || !('nearBlock' in state)) return null
  const raw = (state as { nearBlock?: unknown }).nearBlock
  if (!raw || typeof raw !== 'object') return null
  const r = raw as Record<string, unknown>
  if (r.saved === true && !signedIn) return null
  const block = typeof r.block === 'string' && BLOCK_RE.test(r.block) ? r.block : undefined
  const blockGroup = !block && typeof r.blockGroup === 'string' && BLOCK_GROUP_RE.test(r.blockGroup) ? r.blockGroup : undefined
  if (!block && !blockGroup) return null
  const place = typeof r.place === 'string' && r.place.trim() ? r.place.trim() : undefined
  const placeName = typeof r.placeName === 'string' && r.placeName.trim() ? r.placeName.trim() : undefined
  const level = typeof r.level === 'string' && LEVELS.includes(r.level) ? (r.level as ReelLevel) : undefined
  return { block, blockGroup, place, placeName, ...(level && { level }), ...(r.saved === true && { saved: true as const }) }
}

/** The address of the reader's own towns and topics. Signed in, the plain `/reels` can be My block's (#6103). */
export const MY_TOWNS_REELS = '/reels?tab=following'

/**
 * Whether plain Reels is My block's (#6103; owner, 2027-01-02: "my block is supposed to be the default location when signed in").
 * It is for a signed-in reader, unless the address or the step that led here names something else: a tab, a choice, one clip.
 */
export const startsOnBlock = (o: { signedIn: boolean; choice: boolean; tab: string | null; clip: boolean }): boolean => o.signedIn && !o.choice && !o.tab && !o.clip

/** The area saved with the account, as the clips' request takes it. It is never put in the address. */
export function savedNearBlock(saved: { following: boolean; block_group_geoid?: string | null; near?: { governing?: { jurisdiction_id?: string | null; name?: string | null } | null } | null } | undefined): NearBlockFilter | null {
  if (!saved?.following || !saved.block_group_geoid) return null
  const town = saved.near?.governing
  return { blockGroup: saved.block_group_geoid, place: town?.jurisdiction_id ?? undefined, placeName: town?.name ?? undefined, saved: true }
}

export interface LevelButton extends ReelLevelTotal {
  label: string
  on: boolean
}

/**
 * The areas to zoom out through, as buttons (#5624): Block, Neighborhood, ZIP code, then the town. The two Census areas between a
 * block and a ZIP code are one button: the narrower one, unless only the wider has a clip.
 */
export function levelButtons(levels: readonly ReelLevelTotal[], shown: ReelLevel | null, placeName?: string): LevelButton[] {
  const between = levels.filter((l) => l.level === 'block_group' || l.level === 'tract')
  const hood = between.find((l) => l.level === shown) ?? between.find((l) => l.total > 0) ?? between[0]
  const label = { block: 'Block', block_group: 'Neighborhood', tract: 'Neighborhood', zip: 'ZIP code', place: placeName ?? 'Town' }
  return levels
    .filter((l) => !between.includes(l) || l === hood)
    .map((l) => ({ ...l, label: label[l.level], on: l.level === shown }))
}

const AREA: Record<ReelLevel, string> = { block: 'on your block', block_group: 'in your neighborhood', tract: 'in your neighborhood', zip: 'in your ZIP code', place: 'in your town' }

/** What the list near the reader holds: "3 clips in your neighborhood. None on your block yet." */
export function nearBlockBanner(shown: ReelLevel | null | undefined, total: number | null, near: NearBlockFilter): string | null {
  if (!shown) return null
  const area = shown === 'place' && near.placeName ? `in ${near.placeName}` : AREA[shown]
  const count = `${(total ?? 0).toLocaleString('en-US')} ${total === 1 ? 'clip' : 'clips'} ${area}`
  const asked: ReelLevel = near.block ? 'block' : 'block_group'
  // Said only when the page widened by itself; an area the reader pressed needs no reason.
  const widened = !near.level && AREA[shown] !== AREA[asked]
  return widened ? `${count}. None ${AREA[asked]} yet.` : count
}
