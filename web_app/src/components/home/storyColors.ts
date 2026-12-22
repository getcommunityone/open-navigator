import { HOUSE_THEME, STANCE_GREEN } from '../../utils/houseTheme'
import { splitBoxes, type Stance } from '../../utils/boxSplit'

/** The stance green lives in `houseTheme.ts` so the tone charts' `--for` reads the same value (#3566). */
export { STANCE_GREEN }

/** Box colours: green for, the house theme's muted red against, a grey for meetings without a stance, the empty tint. */
export const BOX_COLORS: Record<Stance | 'meetings' | 'none', string> = {
  against: HOUSE_THEME.seg[3]!, // muted red
  for: STANCE_GREEN, // green (#3566)
  question: HOUSE_THEME.seg[6]!, // a question takes no side: drawn as No side (#1110)
  neutral: HOUSE_THEME.seg[6]!, // plum
  meetings: '#9AA5A9',
  none: HOUSE_THEME.neutral,
}

/** States with meetings but no stance on record, light to dark by their real meeting count (#1103). */
export const MEETING_GREYS = ['#D2D8DA', '#B3BCC0', '#8F9A9F', '#6B777D'] as const

export const STANCE_LABEL: Record<Stance, string> = {
  against: 'Spoke against',
  for: 'Spoke for',
  question: 'Asked a question',
  neutral: 'Spoke, no side',
}

/**
 * The stance colour of a group, by its key or its known label ("Spoke for", "Took no side"...), or null when the group is not
 * a stance. A chart of speakers draws each stance in its map colour whatever its rank, and a chart of anything else never
 * takes these colours (#1674).
 */
const STANCE_BY_NAME: Record<string, Stance> = {
  for: 'for',
  'spoke for': 'for',
  against: 'against',
  'spoke against': 'against',
  question: 'question',
  'asked a question': 'question',
  neutral: 'neutral',
  'spoke, no side': 'neutral',
  'took no side': 'neutral',
}
export function stanceGroupColor(key: string): string | null {
  const stance = STANCE_BY_NAME[key.trim().toLowerCase()]
  if (!stance) return null
  return stance === 'question' ? QUESTION_COLOR : BOX_COLORS[stance]
}

/** A colour mixed toward white by `amount` (0 = unchanged, 1 = white). */
export function tint(hex: string, amount: number): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim())
  if (!m) return hex
  const n = parseInt(m[1]!, 16)
  const mix = (c: number) => Math.round(c + (255 - c) * Math.min(1, Math.max(0, amount)))
  const out = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(mix)
  return '#' + out.map((c) => c.toString(16).padStart(2, '0')).join('').toUpperCase()
}

/**
 * "Asked a question" where a chart lists it as its own group: a lighter tint of the "Spoke, no side" plum. The maps still
 * merge questions into no side (#1110), so `BOX_COLORS.question` is unchanged.
 */
export const QUESTION_COLOR = tint(BOX_COLORS.neutral, 0.45)

/**
 * #1117: an area with no counted speakers where Jev (an AI classifier) read the public as mostly opposed in at least one
 * meeting: a lighter tint of the Spoke against colour, so it reads as related to, but not the same as, counted speakers.
 */
// #2275 (owner, 7 Dec 2026): "I prefer red and green, the milder variations seem confusing": full red, no pink.
export const PUBLIC_AGAINST_COLOR = BOX_COLORS.against
/** #1117: the outline around an area where Jev read officials as siding against the public. */
export const DISAGREEMENT_STROKE = '#1c1917'
// Only the data center maps draw this tint (the speaker maps).
// No "(AI reading)" in visible labels (owner, #1277); the method note under the map names the classifier.
// The key says how this tint differs from red "Spoke against": it is about a meeting as a whole, not counted speakers
// (#1674), in a reader's words (#1769).
export const PUBLIC_AGAINST_LABEL = 'The public was mostly against at a meeting'
export const DISAGREEMENT_LABEL = 'Officials for, most public speakers against'

/** Jev's two served meeting counts for an area (#1117); missing means 0. */
export interface LeanCounts extends OfficialActionCounts {
  public_against_meetings?: number | null
  disagreement_meetings?: number | null
}

const count = (n: number | null | undefined) => Math.max(0, n || 0)

/**
 * The hover line for an area's reading, or null when both counts are 0: "The public mostly opposed in 3
 * meetings; officials were for and most public speakers against in 1." Supported and mixed readings are never served, so never shown.
 */
export function leanLine(l: LeanCounts | null | undefined): string | null {
  const pa = count(l?.public_against_meetings)
  const dis = count(l?.disagreement_meetings)
  const m = (n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? 'meeting' : 'meetings'}`
  const parts: string[] = []
  if (pa > 0) parts.push(`the public mostly opposed in ${m(pa)}`)
  if (dis > 0) parts.push(`officials were for and most public speakers against in ${m(dis)}`)
  const of = count(l?.official_action_for_meetings)
  const oa = count(l?.official_action_against_meetings)
  // #1136: only where the public didn't comment (the mart sets official_action only there).
  if (of > 0) parts.push(`where the public didn't comment, officials approved a project in ${m(of)}`)
  if (oa > 0) parts.push(`${of > 0 ? '' : "where the public didn't comment, "}officials denied, paused or tabled it in ${m(oa)}`)
  if (!parts.length) return null
  const line = parts.join('; ')
  return `${line.charAt(0).toUpperCase()}${line.slice(1)}.`
}

/** The fill for an area's dots or boxes that have no stance band: the AI-reading tint, else `fallback` (grey or empty). */
export function leanFill(l: LeanCounts | null | undefined, fallback: string): string {
  return count(l?.public_against_meetings) > 0 ? PUBLIC_AGAINST_COLOR : fallback
}

/** True when the area should carry the disagreement outline. */
export const hasDisagreement = (l: LeanCounts | null | undefined) => count(l?.disagreement_meetings) > 0

/**
 * #1136: where the public didn't comment, what officials did with the data center item (Jev's reading of the outcome,
 * `official_action_*_meetings`). Drawn as lighter tints still of Spoke for / Spoke against, so the legend keeps its four
 * colours (#1111) and a note under the map explains them; lighter than the public-against tint.
 */
export interface OfficialActionCounts {
  official_action_for_meetings?: number | null
  official_action_against_meetings?: number | null
}
export type OfficialSide = 'official_against' | 'official_for'
export const OFFICIAL_COLORS: Record<OfficialSide, string> = {
  // #2275: full red and green, no lighter tints.
  official_against: BOX_COLORS.against,
  official_for: BOX_COLORS.for,
}
export const OFFICIAL_ACTION_NOTE_LABEL = 'Where the public didn’t comment'

export const hasOfficialAction = (l: OfficialActionCounts | null | undefined) =>
  count(l?.official_action_for_meetings) > 0 || count(l?.official_action_against_meetings) > 0

/** True when `byState` governs filtered official-action counts (empty `[]` or rows carrying `official_action_*`, #1603). */
export const byStateHasOfficialActionFields = (rows: ReadonlyArray<OfficialActionCounts> | null | undefined): boolean =>
  Boolean(
    rows != null &&
      (rows.length === 0 ||
        rows.some(
          (r) => r.official_action_for_meetings !== undefined || r.official_action_against_meetings !== undefined,
        )),
  )

/**
 * #1603: Align a state's official-action counts with the active `byState` filter (site / strength).
 * When `byState` serves `official_action_*` fields (or is empty `[]` because no meetings matched), those filtered
 * counts always win — even when 0 or when the state is absent from `byState` — so bands, hover lines, and table cells
 * never leak unfiltered national counts. When a non-empty `byState` omits those fields (non-data-center stories or
 * older API copies), `stanceRow` passes through unchanged.
 */
export function resolveStateOfficialAction<T extends OfficialActionCounts>(
  byStateRow: OfficialActionCounts | null | undefined,
  stanceRow: T | undefined,
  byStateProvidesOfficial: boolean,
  makeEmpty?: () => T,
): T | undefined {
  if (!byStateProvidesOfficial) return stanceRow
  const officialFor = byStateRow?.official_action_for_meetings ?? 0
  const officialAgainst = byStateRow?.official_action_against_meetings ?? 0
  if (!stanceRow) {
    if ((officialFor === 0 && officialAgainst === 0) || !makeEmpty) return undefined
    return {
      ...makeEmpty(),
      official_action_for_meetings: officialFor,
      official_action_against_meetings: officialAgainst,
    }
  }
  return {
    ...stanceRow,
    official_action_for_meetings: officialFor,
    official_action_against_meetings: officialAgainst,
  }
}

/**
 * #1136: an area's boxes (in band order) by what officials did, in proportion to its real meetings: against or paused,
 * then approved, then the rest null (grey). Always `boxes` long; all null without an officials' action. Nothing is
 * estimated: counts larger than the area's meetings just fill the area.
 */
export function officialBands(l: OfficialActionCounts | null | undefined, meetings: number, boxes: number): Array<OfficialSide | null> {
  const oa = count(l?.official_action_against_meetings)
  const of = count(l?.official_action_for_meetings)
  if (oa + of === 0 || boxes <= 0) return new Array(Math.max(0, boxes)).fill(null)
  const grey = Math.max(0, count(meetings) - oa - of)
  const split = splitBoxes({ speakers_against: oa, speakers_for: of, speakers_question: 0, speakers_neutral: grey }, boxes)
  const out: Array<OfficialSide | null> = []
  for (let i = 0; i < split.against; i++) out.push('official_against')
  for (let i = 0; i < split.for; i++) out.push('official_for')
  while (out.length < boxes) out.push(null)
  return out
}

/** The map card's rank mark (#2491): neutral ink, never a side colour, so a rank can't read as for or against. */
export const RANK_INK = '#292524'
