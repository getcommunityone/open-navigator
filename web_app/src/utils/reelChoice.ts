// One choice at a time on Reels (#5589): a topic, a place, a state, a meeting or words. It lives in the address, so a reload
// and a shared link give the same clips and the same label. Pure, so it is tested.
import type { ReelQuery } from '../api/reels'
import { formatDateOnly } from '../lib/dates'
import { themeLabel } from '../lib/themeLabel'
import { CLIP_DATE, type PickedReel, type Reel } from './reels'
import { stateName } from './routeMeta'

export interface ReelChoice {
  kind: 'theme' | 'topic' | 'place' | 'state' | 'meeting' | 'q' | 'viral' | 'side'
  value: string
  /** With a theme only: the one town its clips are from (#5710). */
  place?: string
}

/** The shortest and longest words the API takes. */
export const SEARCH_MIN = 2
export const SEARCH_MAX = 80

/** The largest meeting id the API takes. */
const MEETING_MAX = 2_147_483_647

const VALID: Record<ReelChoice['kind'], (v: string) => boolean> = {
  q: (v) => v.length >= SEARCH_MIN && v.length <= SEARCH_MAX,
  meeting: (v) => /^[1-9]\d{0,9}$/.test(v) && Number(v) <= MEETING_MAX,
  place: (v) => v.length > 0 && v.length <= 120,
  state: (v) => /^[A-Z]{2}$/.test(v),
  topic: (v) => /^[a-z0-9-]{1,120}$/.test(v),
  theme: (v) => v.length > 0 && v.length <= 120,
  viral: (v) => v === 'viral',
  side: (v) => v === 'side',
}
/** Chosen by the kind of clip, written `?kinds=`. */
const byKind = (kind: ReelChoice['kind']): kind is 'viral' | 'side' => kind === 'viral' || kind === 'side'
const KINDS = Object.keys(VALID) as ReelChoice['kind'][]

/**
 * The choice in the address. A theme can be of one place (`?theme=Parks&place=…`, #5710). Of any other two in a hand-made
 * link only one is on, the first of `KINDS`, and the label says which.
 * `?state=AL&city=…` is no choice: it is how a town picked in the header was written on this page before #5589.
 */
export function readChoice(params: URLSearchParams): ReelChoice | null {
  const [theme, place] = [params.get('theme')?.trim() ?? '', params.get('place')?.trim() ?? '']
  if (VALID.theme(theme) && VALID.place(place) && !params.has('q') && !params.has('meeting')) return { kind: 'theme', value: theme, place }
  const clips = params.get('kinds')?.trim()
  if (clips === 'viral' || clips === 'side') return { kind: clips, value: clips }
  for (const kind of KINDS) {
    if (kind === 'state' && params.has('city')) continue
    if (byKind(kind)) continue
    const value = params.get(kind)?.trim() ?? ''
    if (VALID[kind](value)) return { kind, value }
  }
  return null
}

export const choiceKey = ({ kind, value, place }: ReelChoice): string => `${kind}:${value}${place ? `@${place}` : ''}`

/** The choice as the page's address has it. */
export const choiceParams = ({ kind, value, place }: ReelChoice): URLSearchParams =>
  byKind(kind) ? new URLSearchParams({ kinds: kind }) : new URLSearchParams({ [kind]: value, ...(place && { place }) })

/** What the API is asked for. */
export const choiceQuery = ({ kind, value, place }: ReelChoice): ReelQuery =>
  byKind(kind) ? { kinds: [kind] } : kind === 'meeting' ? { meeting: Number(value) } : { [kind]: value, ...(place && { place }) }

export const clipCount = (n: number): string => `${n.toLocaleString('en-US')} ${n === 1 ? 'clip' : 'clips'}`
export const playAllLabel = (n: number): string => `Play all ${n.toLocaleString('en-US')}`

const KIND_LABEL: Record<ReelChoice['kind'], string> = { theme: 'Topic', topic: 'Topic', place: 'Place', state: 'State', meeting: 'Meeting', q: 'Search', viral: 'Clips', side: 'Clips' }

/** What the bar says is on. A topic, a place and a meeting are named by their own clips, so `name` is null until one is here. */
export function choiceLabel({ kind, value, place }: ReelChoice, first: (Pick<Reel, 'place' | 'date'> & Partial<Pick<Reel, 'topics'>>) | undefined): { kind: string; name: string | null } {
  const name = {
    theme: () => (place ? [themeLabel(value), first?.place].filter(Boolean).join(' · ') : themeLabel(value)),
    topic: () => first?.topics?.find((t) => t.slug === value)?.name ?? null,
    state: () => stateName(value) ?? value,
    q: () => `“${value}”`,
    place: () => first?.place || null,
    meeting: () => [first?.place, formatDateOnly(first?.date, CLIP_DATE)].filter(Boolean).join(' · ') || null,
    viral: () => 'Viral clips',
    side: () => 'Both sides',
  }[kind]()
  return { kind: KIND_LABEL[kind], name }
}

/** Where the reader is in one list: the clip, its number in case that clip is skipped, and the moments chosen from it. */
export interface ListPlace {
  index: number
  id: string | null
  picked: PickedReel[]
}
export const LIST_START: ListPlace = { index: 0, id: null, picked: [] }

/** The number of the clip to show. A chosen list has an end after its last clip (`hasEnd`); a tab stays on its last clip. */
export function placeIn(shown: readonly Pick<Reel, 'id'>[], { index, id }: ListPlace, hasEnd: boolean): number {
  const at = id === null ? -1 : shown.findIndex((r) => r.id === id)
  return at >= 0 ? at : Math.min(index, hasEnd ? shown.length : shown.length - 1)
}

/**
 * `text` with `<mark>` around the searched words, for `highlightSnippet`. The API finds clips by the same rule
 * (`api/reel_search.py`): five letters or more anywhere, fewer where a word starts, one letter only on its own.
 */
export function markWords(text: string, q: string): string {
  const words = [...new Set(q.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [])].sort((a, b) => b.length - a.length)
  if (words.length === 0) return text
  const pattern = words.map((w) => (w.length >= 5 ? w : `(?<![\\p{L}\\p{N}])${w}${w.length === 1 ? '(?![\\p{L}\\p{N}])' : ''}`)).join('|')
  return text.replace(new RegExp(pattern, 'giu'), (found) => `<mark>${found}</mark>`)
}

type KeyPress = Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'metaKey' | 'altKey'> & { target: unknown; repeat?: boolean }
const inside = (target: unknown, selector: string) => Boolean((target as Element | null)?.closest?.(selector))

/**
 * What a key does on Reels: left and right go through a meeting's clips, up and down from meeting to meeting, M opens or
 * closes the Topic map (once, however long it is held), Space plays. Nothing where the keyboard belongs to a field, and a
 * button in focus keeps Space: it presses it. Page Up and Page Down change the meeting too, unless there is something to
 * scroll: a window too short for the page, or the panel in focus.
 */
export function reelKey(e: KeyPress, pageScrolls = false): 'next' | 'previous' | 'nextMeeting' | 'previousMeeting' | 'map' | 'play' | null {
  if (e.ctrlKey || e.metaKey || e.altKey || inside(e.target, 'input, textarea, select, [contenteditable="true"]')) return null
  if (e.key === 'ArrowDown') return 'nextMeeting'
  if (e.key === 'ArrowUp') return 'previousMeeting'
  if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
    // A video, a slider, a row of tabs and a sheet use these two keys themselves.
    if (inside(e.target, 'video, [role="slider"], [role="tablist"], [role="dialog"]')) return null
    return e.key === 'ArrowRight' ? 'next' : 'previous'
  }
  if (e.key === 'PageDown' || e.key === 'PageUp') {
    if (pageScrolls || inside(e.target, '[data-testid="meeting-panel"], [role="dialog"]')) return null
    return e.key === 'PageDown' ? 'nextMeeting' : 'previousMeeting'
  }
  if (e.key.toLowerCase() === 'm') return e.repeat ? null : 'map'
  return e.key === ' ' && !inside(e.target, 'button, summary, [role="button"]') ? 'play' : null
}
