// The state map's own words (#1769): the key's entries for public comments, what a place adds to the line under the map,
// and the notes. Written for a reader who doesn't know how the data is made: no "caption", "cue", "stance on record" or
// "classifier". Pure, so the strings are held by tests.

const fmt = (n: number) => n.toLocaleString('en-US')
const count = (n: number | null | undefined) => Math.max(0, n ?? 0)
const meetings = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

/** The served counts of a place the words are built from (a subset of the map's `PlaceCount`). */
export interface PlaceComments {
  /** Public comments found in the meeting's captions. */
  caption_comments?: number | null
  /** Of those, the ones whose words were words of support, and of opposition. The rest could not be sorted. */
  caption_for_cues?: number | null
  caption_against_cues?: number | null
  /** Meetings where officials were read as supportive, opposed, or divided or unclear. */
  official_for_meetings?: number | null
  official_against_meetings?: number | null
  official_divided_meetings?: number | null
}

/** The key's three entries for public comments sorted by their words. */
export const COMMENT_KEY = {
  for: 'Public comments with words of support',
  against: 'Public comments with words of opposition',
  other: 'Other public comments',
} as const

/** A county where no public comment or speaker is known and officials' position is. */
export const OFFICIALS_ONLY_LABEL = 'Only officials’ position is known (see the table)'
/** The ring drawn on a city, town or school district that has meetings. */
export const RING_LABEL = 'Circle: a city or town with meetings (bigger = more meetings)'
/** The square drawn on a school district that has meetings (#1707). */
/** #2264: the national stance map's squares fill each state's shape; the colour bands are the real shares, not a count of squares. */
export const STATE_GRID_CAPTION_SPEAKERS = "each state is split left to right by the share of its speakers on each side; a square is part of the shape, not one meeting"
export const STATE_GRID_CAPTION_MEETINGS = "each state is split left to right by the share of its meetings leaning each way; a square is part of the shape, not one meeting"

export const SCHOOL_RING_LABEL = 'Square: a school district with meetings'

/** #1693: the county map can't yet tell a county we record from one we don't, so its empty color says so, not "calm". */
export const COVERAGE_NOTE =
  'A county with no color may be one where this never came up, or one we have no recordings from. We can’t yet tell them apart by county.'
/** Under the key, where a county is colored by its public comments. */
export const COMMENT_NOTE =
  'How to read the colors: each public comment is sorted by its words, such as “support” or “oppose”. A comment can be about a project, a limit on data centers or another proposal, so a color shows the comment’s tone, not a count of who is for or against data centers.'
/** Added where software's reading of a meeting colors or outlines a county. */
export const READING_NOTE =
  'Software also read each meeting’s transcript. The map shows two of its findings only: the public was mostly against, or officials sided against the public.'

/**
 * A place's public comments in one sentence, naming only what was found, so no 0 is stated: "5 public comments: 2 with
 * words of support, 1 with words of opposition, 2 other." Null with no comment.
 */
export function commentsLine(p: PlaceComments): string | null {
  const total = count(p.caption_comments)
  if (!total) return null
  // A row can carry more sorted comments than comments; neither kind is ever more than the total.
  const pro = Math.min(total, count(p.caption_for_cues))
  const con = Math.min(total - pro, count(p.caption_against_cues))
  const other = total - pro - con
  const head = `${fmt(total)} public ${total === 1 ? 'comment' : 'comments'}`
  if (pro + con === 0) return `${head}, with no clear side.`
  const all = total === 1 ? '' : 'all '
  if (pro === total) return `${head}, ${all}with words of support.`
  if (con === total) return `${head}, ${all}with words of opposition.`
  const parts = [pro ? `${fmt(pro)} with words of support` : null, con ? `${fmt(con)} with words of opposition` : null, other ? `${fmt(other)} other` : null]
  return `${head}: ${parts.filter(Boolean).join(', ')}.`
}

/**
 * What officials did, from the reading of the place's meetings, naming only what was found. With nothing found it says so
 * when the place has public comments (the reader then knows the gap), and is null otherwise.
 */
export function officialsLine(p: PlaceComments, hasComments: boolean): string | null {
  const pro = count(p.official_for_meetings)
  const con = count(p.official_against_meetings)
  const split = count(p.official_divided_meetings)
  if (pro + con + split === 0) return hasComments ? 'Officials’ position is not known.' : null
  const parts = [pro ? `supportive in ${meetings(pro)}` : null, con ? `opposed in ${meetings(con)}` : null, split ? `divided or unclear in ${meetings(split)}` : null]
  return `Officials were ${parts.filter(Boolean).join(', ')}.`
}

/** One place's part of the line under the map: its comments, then its officials. Empty when it has nothing to add. */
export function placeWords(p: PlaceComments): string {
  const comments = commentsLine(p)
  return [comments, officialsLine(p, comments != null)].filter(Boolean).join(' ')
}

/**
 * #2342: a town ring's radius in grid steps, on a square-root scale of its meetings so the ring's area follows the
 * count: from 0.5 steps (fewest) to 2.4 (most). The page's own town never drops below 1 step, so it stays easy to find.
 */
export function ringRadiusSteps(meetings: number, maxMeetings: number, isScopeCity: boolean): number {
  const share = maxMeetings > 0 ? Math.sqrt(Math.max(0, meetings) / maxMeetings) : 0
  const r = 0.5 + 1.9 * share
  return isScopeCity ? Math.max(1, r) : r
}
