/**
 * #2420: the one measure behind the home page's data-centers shape map, at both levels. A state's national colour and its
 * counties' colours after the drill are computed here from the same readings (`readingKey`'s `areaMeasure`), so a state
 * the national map coloured can never turn into "no public comments took a side" on the way in. Pure (no component
 * imports), so the rule is tested without rendering a map.
 */
import { bandSides, speakersOf, type Stance, type StanceCounts } from '../../utils/boxSplit'
import type { TopicAreaReading, TopicCompare, TopicNeutral, TopicRecordedPlace } from '../../api/topics'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { BOX_COLORS, OFFICIAL_COLORS, leanFill, officialBands } from './storyColors'
import type { StateStance } from './StoryStatesMap'
import { HOUSE_THEME } from '../../utils/houseTheme'
import type { LegendItem } from '../chart/ChartFrame'
import { rollUpCounties } from '../stance/countyRollup'
import {
  NOT_CHECKED,
  areaReading,
  compareReading,
  placeReading,
  DIVIDED_COLOR,
  readingColor,
  readingSquareCounts,
  readingThin,
  shownFill,
  sumReadings,
  type AreaReading,
  type PlaceReadingFields,
  type ReadingFill,
} from './readingKey'

/** How many slices an area's fill is cut into when it splits by side (left to right), as the waffle's squares were. */
export const SLOTS = 40

const fmt = (n: number) => n.toLocaleString('en-US')

/** The empty colour of a county with no meetings. */
export const COUNTY_LIGHT = '#f8fafc'

/**
 * #2449 (owner, 8 Dec 2026: "green if for and red if against and gray if neither"): the one grey of a county with meetings
 * where neither side leads (no side, neutral, mixed, no reading, thin). The same grey as the key's "Neither".
 */
export const NEITHER_COLOR = BOX_COLORS.meetings

/**
 * A county's whole fill on the state maps' Comments view: for or against where it has its own reading, else the one grey,
 * the same as the key's "Unknown" (#2468, owner 8 Dec 2026). Meetings no longer change it: a county without a reading is grey.
 */
export function countyShade(side: Stance | null | undefined, _meetings: number, restrict: boolean): string {
  if (side === 'for' || side === 'against') return readingColor(side, false, restrict)
  return NEITHER_COLOR
}

/** What a drilled state shows, from what its places returned. Officials never fall to town bubbles: counties stay shaded. */
export type DrilledMode = 'loading' | 'counties' | 'state' | 'meetings'
/** The fill of a drilled state's counties while their readings load (#2533): a light slate that shows the white outlines and
 * is not the grey of "Unknown", so nothing reads as an answer before one has arrived. */
export const COUNTY_LOADING = '#e2e8f0'

/** A drilled county's fill: the loading slate until the state's readings answer, then its own colour (or the light base). */
export const drilledCountyFill = (mode: DrilledMode, colour: string | undefined): string => (mode === 'loading' ? COUNTY_LOADING : colour ?? COUNTY_LIGHT)

export function drilledMode(o: { ready: boolean; countiesHaveSides: boolean; nationalSide: boolean; compare: TopicCompare }): DrilledMode {
  if (!o.ready) return 'loading'
  if (o.countiesHaveSides || o.compare === 'officials') return 'counties'
  // #2916: nothing coloured at all: the counties shade by their meetings, never town dots.
  return o.nationalSide ? 'state' : 'meetings'
}

/** Whether a state map keeps its Comments layer when no county has a side yet (Voting officials: shaded counties, not towns). */
export const keepsCountyShading = (compare: TopicCompare | null | undefined): boolean => compare === 'officials'

/** A state-level colour as one of the three: its for / against colour in full, the light base if empty, else the one grey. */
export function threeColour(colour: string, restrict: boolean): string {
  if (colour === COUNTY_LIGHT || colour === BOX_COLORS.none) return COUNTY_LIGHT
  // #2141: a small sample keeps its lighter colour.
  if (colour === readingColor('for', true, restrict) || colour === readingColor('against', true, restrict)) return colour
  if (colour === readingColor('for', false, restrict) || colour === BOX_COLORS.for) return readingColor('for', false, restrict)
  if (colour === readingColor('against', false, restrict) || colour === BOX_COLORS.against) return readingColor('against', false, restrict)
  return NEITHER_COLOR
}

export interface StateColourInput {
  st?: StateStance
  meetings: number
  maxMeetings: number
  /** True when the page has stance rows at all (`stance` was served). */
  hasStance: boolean
  /** The unit is meetings (a topic reading), not counted speakers. */
  byMeetings: boolean
  /** A restrict question draws for = red, against = teal (#2134). */
  restrict: boolean
}

/**
 * A state's fill as `n` left-to-right slices: the colours the waffle's squares had, band for band, so the shape map shows
 * the same measure. A v4 reading is one colour (or its for/against shares); a speaker split is banded by its counts; a
 * state with meetings and no side is grey by meetings (or tinted by what officials did).
 */
export function stateSlotColours(i: StateColourInput, n = SLOTS): string[] {
  const { st } = i
  if (st?.readingNotChecked) return new Array<string>(n).fill(NOT_CHECKED.fill)
  const sides: Array<Stance | null> = st?.readingSquares ? bandSides(st.readingSquares, n) : st?.readingFill ? new Array<Stance | null>(n).fill(st.readingFill) : bandSides(st, n)
  const officials = !i.byMeetings && speakersOf(st) === 0 && (st?.public_against_meetings ?? 0) <= 0 ? officialBands(st, i.meetings, n) : []
  // #2635: one grey, the key's "Unknown", for a state with meetings and no reading of its own. The darker-by-meetings ramp
  // drew four greys that the key could not tell apart.
  const grey = BOX_COLORS.meetings
  return sides.map((side, k) => {
    if (side) return side === 'for' || side === 'against' ? readingColor(side, st?.readingThin === true, i.restrict) : BOX_COLORS[side]
    if (i.meetings > 0 && i.hasStance && officials[k]) return OFFICIAL_COLORS[officials[k]!]
    if (i.meetings > 0) return i.hasStance ? leanFill(st, grey) : grey
    return BOX_COLORS.none
  })
}

/** Runs of equal colours as gradient stops with hard edges, or the one colour when the whole area is it. */
export function fillStops(colours: readonly string[]): { flat: string } | { stops: { offset: number; colour: string }[] } {
  const first = colours[0] ?? BOX_COLORS.none
  if (colours.every((c) => c === first) || colours.some((c) => c.startsWith('url('))) return { flat: first }
  const stops: { offset: number; colour: string }[] = []
  colours.forEach((c, k) => {
    if (stops.length && stops[stops.length - 1]!.colour === c) return
    stops.push({ offset: k / colours.length, colour: c })
  })
  // A hard edge: each run ends where the next begins.
  return { stops }
}

/** One area's measure, from one reading (the same function for a state and a county). */
export interface AreaMeasure {
  fill: ReadingFill | null
  thin: boolean
  notChecked: boolean
  /** The shares its fill splits by (publishable areas with enough meetings), else null: one colour. */
  squares: StanceCounts | null
  /** Meetings where the public took a side: for + against, only where a side is shown. */
  sided: number
  for: number
  against: number
  reading: AreaReading
  /** #3346: the public took both sides here: the area is drawn Divided (`DIVIDED_COLOR`), whole. */
  divided?: boolean
}

export function areaMeasure(reading: AreaReading, neutral: TopicNeutral = 'exclude'): AreaMeasure {
  const fill = shownFill(reading, neutral)
  const sidedFill = fill === 'for' || fill === 'against'
  return {
    fill,
    thin: readingThin(reading),
    notChecked: reading.publishReason === 'not_validated',
    squares: readingSquareCounts(reading, neutral),
    sided: sidedFill ? reading.for + reading.against : 0,
    for: reading.for,
    against: reading.against,
    reading,
  }
}

/** The county measures of a state: the API's area row where it has one, else the sum of the governments placed in it. */
export function countyMeasures(o: {
  byCounty: readonly TopicAreaReading[] | null | undefined
  placesByCounty: ReadonlyMap<string, readonly PlaceReadingFields[]>
  compare: TopicCompare
  officialsValidated: boolean
  neutral: TopicNeutral
}): Map<string, AreaMeasure> {
  const api = new Map((o.byCounty ?? []).map((a) => [a.area_id, a]))
  const ids = new Set<string>([...api.keys(), ...o.placesByCounty.keys()])
  const out = new Map<string, AreaMeasure>()
  for (const id of ids) {
    const row = api.get(id)
    const r = compareReading(row ? areaReading(row) : sumReadings((o.placesByCounty.get(id) ?? []).map(placeReading)), o.compare, o.officialsValidated)
    if (r.read > 0) out.set(id, areaMeasure(r, o.neutral))
  }
  return out
}

/** A state's headline number from its national row: speakers or meetings that took a side (for + against). */
export const stateSided = (st: StateStance | undefined): number => Math.max(0, st?.speakers_for ?? 0) + Math.max(0, st?.speakers_against ?? 0)

export interface Rank {
  rank: number
  total: number
}

/** Rank by value, largest first; ties share a rank. Only values above zero are ranked; the rest get null, never a last place. */
export function rankOf(values: ReadonlyMap<string, number>, id: string): Rank | null {
  const v = values.get(id) ?? 0
  if (v <= 0) return null
  let above = 0
  let total = 0
  for (const x of values.values()) {
    if (x <= 0) continue
    total += 1
    if (x > v) above += 1
  }
  return { rank: above + 1, total }
}

/** #2611: the rank strip under the callout: every ranked area's bar, the highlighted one's label ("Alabama, #7"), and what
 *  the bars are (states or counties). */
export interface RankStripData {
  bars: number[]
  at: number
  label: string | null
  among: 'states' | 'counties'
}

/** The values of every ranked area, largest first, as 0..1 bar heights, and where `id` sits among them (a tiny strip). */
export function rankStrip(values: ReadonlyMap<string, number>, id: string, o: { name?: string; among?: 'states' | 'counties' } = {}): RankStripData | null {
  const ranked = [...values].filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
  if (ranked.length < 2) return null
  const max = ranked[0]![1]
  const rank = rankOf(values, id)
  return {
    bars: ranked.map(([, v]) => v / max),
    at: ranked.findIndex(([k]) => k === id),
    label: o.name && rank ? `${o.name}, #${rank.rank}` : null,
    among: o.among ?? 'states',
  }
}

export interface CalloutInput {
  name: string
  /** The place's own counts, or null when it has no reading. */
  sided: number
  against: number
  for: number
  rank: Rank | null
  /** "states" or "counties": what the rank is among. */
  among: 'states' | 'counties'
  unit: 'meetings' | 'speakers'
  /** The area's own hover sentence, shown when it has no side to count. */
  line?: string | null
}

export interface Callout {
  title: string
  /** The headline number, or an em dash where no side is shown. Never a made-up figure. */
  value: string
  label: string
  /** #2626: the label without "all against" / "all for", for a card whose Public and Officials rows already give the split. */
  plainLabel: string
  split: string | null
  rank: string | null
  line: string | null
}

/** The callout card's words from real counts (Data Explorer style: name, big value, rank). */
export function calloutFor(c: CalloutInput): Callout {
  const noun = c.unit === 'meetings' ? 'meetings' : 'speakers'
  const has = c.sided > 0
  const parts = [c.against > 0 ? `${fmt(c.against)} against` : null, c.for > 0 ? `${fmt(c.for)} for` : null].filter(Boolean)
  // #2499: when every one that took a side went the same way, the count is said once: "meetings where the public took a side, all against".
  const oneWay = has && parts.length === 1 && (c.against === c.sided || c.for === c.sided) ? (c.against > 0 ? 'all against' : 'all for') : null
  const took = c.unit === 'meetings' ? `${noun} where the public took a side` : `${noun} who took a side`
  return {
    title: c.name,
    value: has ? fmt(c.sided) : '—',
    label: has ? (oneWay ? `${took}, ${oneWay}` : took) : 'no side on record',
    plainLabel: has ? took : 'no side on record',
    split: has && !oneWay && parts.length ? parts.join(' · ') : null,
    rank: has && c.rank ? `#${c.rank.rank} of ${c.rank.total} ${c.among}` : null,
    line: has ? null : c.line ?? null,
  }
}

/**
 * The note on a drilled state whose readings can't be placed on any county but which the national map coloured:
 * "Across Alabama: 6 meetings read for the public's position: mostly against in 6; not yet placed on counties." Null with no
 * reading to state. Never the "no public comments took a side" words.
 */
export function acrossStateNote(name: string, o: { line?: string | null; against: number; for: number }): string | null {
  const parts = [o.against > 0 ? `${fmt(o.against)} against` : null, o.for > 0 ? `${fmt(o.for)} for` : null].filter(Boolean)
  const said = o.line ? o.line.replace(/\.$/, '') : parts.join(', ')
  return said ? `Across ${name}: ${said}; not yet placed on counties.` : null
}

/**
 * An area's fill as `n` slices (a county on the comments layer), in the three colours only (#2449): for, against, and the one
 * grey for every other reading (neutral, mixed, none, not checked). The area has a reading, so it is never null.
 */
export function areaSlotColours(m: AreaMeasure, restrict: boolean, n = SLOTS): string[] {
  if (m.notChecked) return new Array<string>(n).fill(NEITHER_COLOR)
  if (m.divided) return new Array<string>(n).fill(DIVIDED_COLOR)
  if (m.squares) return bandSides(m.squares, n).map((s) => (s === 'for' || s === 'against' ? readingColor(s, m.thin, restrict) : NEITHER_COLOR))
  // #2141: a side from a small sample is drawn in its lighter colour.
  if (m.fill === 'for' || m.fill === 'against') return new Array<string>(n).fill(readingColor(m.fill, m.thin, restrict))
  return new Array<string>(n).fill(NEITHER_COLOR)
}

/** The three-colour fill of a county from slices (a speaker split or a reading): for or against by share, else the grey. */
export function countySolid(colours: readonly string[], restrict: boolean): string {
  const f = readingColor('for', false, restrict)
  const a = readingColor('against', false, restrict)
  const fl = readingColor('for', true, restrict)
  const al = readingColor('against', true, restrict)
  const count = (x: string) => colours.filter((c) => c === x).length
  // #3346: a county whose public took both sides is Divided, whole.
  if (colours.length > 0 && colours.every((c) => c === DIVIDED_COLOR)) return DIVIDED_COLOR
  const nf = count(f) + count(fl)
  const na = count(a) + count(al)
  // #2141: the side's lighter colour when its slices are mostly the small-sample (light) ones.
  const forColour = count(fl) > count(f) ? fl : f
  const againstColour = count(al) > count(a) ? al : a
  if (nf === 0 && na === 0) return NEITHER_COLOR
  if (na === 0) return forColour
  if (nf === 0) return againstColour
  const share = na / (na + nf)
  if (share >= LEAN_SHARE) return againstColour
  if (1 - share >= LEAN_SHARE) return forColour
  return NEITHER_COLOR
}

/** A speaker split (a v1 topic's county, from its governments' counted speakers) as `n` slices, or null with no speakers. */
export function countsSlotColours(c: StanceCounts, n = SLOTS): string[] | null {
  if (speakersOf(c) <= 0) return null
  return bandSides(c, n).map((s) => (s === 'for' || s === 'against' ? BOX_COLORS[s] : NEITHER_COLOR))
}

/** Share of the sided readings one side needs to colour an area as "leaned" and "mostly" (the waffle's own thresholds). */
export const LEAN_SHARE = 0.6
export const MOSTLY_SHARE = 0.8

export type LeanBand = 'mostly against' | 'leaned against' | 'split' | 'leaned for' | 'mostly for'

/** Where the public stood, in words, from the real counts of the readings that took a side. Null with none. */
export function leanBand(against: number, forN: number): LeanBand | null {
  const n = against + forN
  if (n <= 0) return null
  const a = against / n
  if (a >= MOSTLY_SHARE) return 'mostly against'
  if (a >= LEAN_SHARE) return 'leaned against'
  if (1 - a >= MOSTLY_SHARE) return 'mostly for'
  if (1 - a >= LEAN_SHARE) return 'leaned for'
  return 'split'
}

/** "Georgia leaned against: 18 against, 4 for." (#2431). Null where no reading took a side. */
export function leanLine(name: string, against: number, forN: number): string | null {
  const band = leanBand(against, forN)
  if (!band) return null
  const parts = [against > 0 ? `${fmt(against)} against` : null, forN > 0 ? `${fmt(forN)} for` : null].filter(Boolean)
  return `${name} ${band}: ${parts.join(', ')}.`
}

/**
 * #2431 (owner review, "No colour without data"): an area's colour on the shape map is one solid fill, never a left-to-right
 * split (a split across a state read as county data). From the area's slices: where only one side is drawn, that side's colour;
 * where both are, the side with at least `LEAN_SHARE` of the sided slices, else the neutral split colour; where none is, the
 * commonest colour (grey by meetings, or the not-checked hatch).
 */
export function solidColour(colours: readonly string[], restrict: boolean): string {
  const against = new Set([readingColor('against', false, restrict), readingColor('against', true, restrict), BOX_COLORS.against])
  const forSet = new Set([readingColor('for', false, restrict), readingColor('for', true, restrict), BOX_COLORS.for])
  const mode = (list: readonly string[]): string => {
    const n = new Map<string, number>()
    for (const c of list) n.set(c, (n.get(c) ?? 0) + 1)
    return [...n].sort((x, y) => y[1] - x[1])[0]?.[0] ?? BOX_COLORS.none
  }
  const a = colours.filter((c) => against.has(c))
  const f = colours.filter((c) => forSet.has(c))
  if (a.length === 0 && f.length === 0) return mode(colours)
  if (f.length === 0) return mode(a)
  if (a.length === 0) return mode(f)
  const share = a.length / (a.length + f.length)
  if (share >= LEAN_SHARE) return mode(a)
  if (1 - share >= LEAN_SHARE) return mode(f)
  return BOX_COLORS.neutral
}

export type StateLean = 'for' | 'against' | 'neither' | 'none'

/**
 * #2458: which way a state leans, from the same counts the national waffle draws its squares from (a v4 reading's
 * `readingSquares`, else its one `readingFill`, else the speaker counts), so the national map and the drilled map agree.
 * For against against only: with "Exclude neutral" ticked, neutral and no-side readings never win; unticked, a neutral band
 * larger than the sided ones reads as neither. Where both sides are drawn, `LEAN_SHARE` of the sided counts decides, else
 * neither. A state with no meetings is `none`. Never a 40-slot mode, so rounding cannot flip it.
 */
export function stateLean(st: StateStance | undefined, o: { neutral?: TopicNeutral; restrict?: boolean; meetings?: number } = {}): StateLean {
  const meetings = o.meetings ?? st?.meetings ?? 0
  if (!st) return meetings > 0 ? 'neither' : 'none'
  if (st.readingNotChecked) return meetings > 0 ? 'neither' : 'none'
  const c: StanceCounts | null | undefined = st.readingSquares ?? (st.readingFill === 'for' || st.readingFill === 'against' ? { speakers_for: st.readingFill === 'for' ? 1 : 0, speakers_against: st.readingFill === 'against' ? 1 : 0, speakers_question: 0, speakers_neutral: 0 } : st.readingFill === 'neutral' ? null : st)
  const f = Math.max(0, c?.speakers_for ?? 0)
  const a = Math.max(0, c?.speakers_against ?? 0)
  const n = o.neutral === 'include' ? Math.max(0, c?.speakers_neutral ?? 0) : 0
  if (f + a === 0 || n > f + a) return meetings > 0 || speakersOf(st) > 0 ? 'neither' : 'none'
  if (a === 0) return 'for'
  if (f === 0) return 'against'
  const share = a / (a + f)
  if (share >= LEAN_SHARE) return 'against'
  if (1 - share >= LEAN_SHARE) return 'for'
  return 'neither'
}

/** A lean as one of the three colours (#2449): its side in full, the one grey for neither, the light base for none. */
export function leanColour(lean: StateLean, restrict: boolean): string {
  if (lean === 'for' || lean === 'against') return readingColor(lean, false, restrict)
  return lean === 'neither' ? NEITHER_COLOR : COUNTY_LIGHT
}

/** One county's fill on the drilled state's Comments view, and whose reading it is. */
export interface CountyFill {
  /** One solid colour. */
  colour: string
  /** True when the county's own readings reach the rule; false when it shows its state's national colour. */
  own: boolean
  /** True for a county with no meetings: the light base, not its state's colour. */
  blank?: boolean
}

/**
 * #2468 (owner, 8 Dec 2026, reversing #2441): a county whose readings reach the rule takes its own for / against / grey; every
 * other county, with meetings or without, is the one grey of the key's "Unknown", at full opacity. The state's overall lean is
 * never painted on a county. `meetings` only marks
 * `blank` (no meetings) so the note and the card can still tell the two apart. Pure; the ids are the state's county feature ids.
 */
export function countyFills(ids: readonly string[], own: ReadonlyMap<string, readonly string[]>, restrict = false, meetings?: ReadonlyMap<string, number>): Map<string, CountyFill> {
  const out = new Map<string, CountyFill>()
  for (const id of ids) {
    const c = own.get(id)
    if (c) out.set(id, { colour: countySolid(c, restrict), own: true })
    else if (meetings && (meetings.get(id) ?? 0) <= 0) out.set(id, { colour: NEITHER_COLOR, own: false, blank: true })
    else out.set(id, { colour: NEITHER_COLOR, own: false })
  }
  return out
}

/**
 * How many counties carry their own reading: "6 of 67 counties have a reading of their own; the others are shaded by their meetings (#2952)."
 * Null when there is nothing to say (no counties, or all of them carry their own).
 */
export function countySourceNote(_stateName: string, fills: ReadonlyMap<string, CountyFill>): string | null {
  const total = fills.size
  const own = [...fills.values()].filter((f) => f.own).length
  if (total === 0 || own === total) return null
  if (own === 0) return 'No county has a reading of its own yet; counties are shaded by their meetings.'
  return `${fmt(own)} of ${fmt(total)} counties have a reading of their own; the other ${fmt(total - own)} are shaded by their meetings, plain where none were found.`
}


/** A viewBox of exactly `aspect` (width over height) around a bounding box, grown by `pad` each side, never under `minW` wide. */
/**
 * The camera frame for a box at the map's aspect. #2605: `rightInset` (0..1, a share of the frame's width) keeps the box in
 * the area left of a panel drawn over the map's right edge; the frame keeps the map's aspect, the box sits in its left part.
 */
export function fitFrame(b: [number, number, number, number], aspect: number, pad = 0.14, minW = 60, rightInset = 0): [number, number, number, number] {
  const keep = 1 - Math.min(0.6, Math.max(0, rightInset))
  const area = aspect * keep
  let w = Math.max(minW * keep, (b[2] - b[0]) * (1 + pad * 2))
  let h = Math.max(minW / aspect, (b[3] - b[1]) * (1 + pad * 2))
  if (w / h < area) w = h * area
  else h = w / area
  return [(b[0] + b[2]) / 2 - w / 2, (b[1] + b[3]) / 2 - h / 2, w / keep, h]
}

/** One side's line in the drilled callout (#2515): the public's or the officials' meetings for and against. */
export interface SideRow {
  who: 'Public' | 'Officials'
  /** False when no meeting here has been read for this side: the card says "not read yet", never 0. */
  read: boolean
  against: number
  for: number
}

/**
 * #2515 (owner, 8 Dec 2026: "some idea of public for/against and officials for/against with color in the call out"): both
 * sides for one area, from the state's two `places` answers (side=public and side=council), each its own real counts.
 */
export function sideRows(publicArea?: TopicAreaReading | null, officialsArea?: TopicAreaReading | null): SideRow[] {
  const row = (who: SideRow['who'], a?: TopicAreaReading | null): SideRow =>
    a && a.meetings_read > 0 ? { who, read: true, against: a.against_meetings, for: a.for_meetings } : { who, read: false, against: 0, for: 0 }
  return [row('Public', publicArea), row('Officials', officialsArea)]
}

/**
 * #2944: the words beside the card's red and teal counts. With one question chosen they are "against" and "for" that question;
 * under All questions the counts are colour sides (teal can mean against, as on plate readers), so they take the legend's
 * own short words for the topic.
 */
export function sideRowWords(colourWords: ColourWords | null | undefined): { red: string; teal: string } {
  return colourWords ? { red: colourWords.redShort, teal: colourWords.tealShort } : { red: 'against', teal: 'for' }
}

/** The swatch colours of the callout's side rows: the map's own against and for colours. */
export const SIDE_ROW_COLORS = { against: readingColor('against'), for: readingColor('for') } as const

/**
 * #2916 (owner, 9 Dec 2026: "it should be using the shaded regions for meetings"): where no public comment took a side, a
 * topic's Comments map shades each region by its real meetings on one sequential scale, light to dark. A region with no
 * meetings stays the plain light base; no region is ever shaded by an invented number.
 */
export const MEETINGS_RAMP: readonly string[] = HOUSE_THEME.ramp.slice(1)

/** #2916: a region with no meetings on the meetings shading: a light grey, so the white county borders still show. */
export const MEETINGS_NONE = '#e5e7eb'

/** The ramp step for `n` meetings among regions whose busiest has `max` (a square-root scale, so one big city doesn't wash out the rest). */
export function meetingsShade(n: number | null | undefined, max: number): string {
  if (!n || n <= 0 || max <= 0) return MEETINGS_NONE
  const steps = MEETINGS_RAMP.length
  const k = Math.min(steps - 1, Math.floor(Math.sqrt(Math.min(1, n / max)) * steps))
  return MEETINGS_RAMP[k]!
}

/**
 * #2952: on a map that draws sides, a county whose public took no side shades by its real meetings (the same ramp as the
 * no-sides view), so a few sided counties never hide the rest; a county with no meetings stays the plain base.
 */
export function noSideCountyFill(n: number | null | undefined, max: number): string {
  if (!n || n <= 0 || max <= 0) return MEETINGS_NONE
  const steps = NO_SIDE_RAMP.length
  return NO_SIDE_RAMP[Math.min(steps - 1, Math.floor(Math.sqrt(Math.min(1, n / max)) * steps))]!
}

/**
 * #2952: the "meetings, no clear side" ramp beside the for and against colours. Blue, from the house light blue
 * (#7FA6D6), so it never reads as the stance teal ("for") or red ("against"). #3519: pale, its darkest step lighter than
 * the side colours, so the states where residents took a side lead the map and the rest stay background.
 */
export const NO_SIDE_RAMP: readonly string[] = ['#EEF3FA', '#DFE8F4', '#CCDBEE', '#B5CAE5', '#9AB6DA']

/** #2952: a county fill that is neither for nor against (no reading, or a reading where no side leads). */
export const isSideless = (fill: { own: boolean; colour: string } | undefined): boolean => !fill || !fill.own || fill.colour === NEITHER_COLOR

/** #2952: the key row for those counties, named with the real range; nothing when no such county has meetings. */
export function meetingsNoSideKey(subject: string, max: number): LegendItem[] {
  if (max <= 0) return []
  return [{ key: 'meetings-ramp', label: `Meetings on ${subject}, no clear side: 1 to ${fmt(max)}`, color: NO_SIDE_RAMP[NO_SIDE_RAMP.length - 1]!, shape: 'ramp', ramp: NO_SIDE_RAMP }]
}

/** The key for the meetings shading: the ramp itself, named with the real range, and the plain base for none. */
export function meetingsKey(subject: string, max: number): LegendItem[] {
  return [
    { key: 'meetings-ramp', label: `Meetings on ${subject}: 1 to ${fmt(max)}`, color: MEETINGS_RAMP[MEETINGS_RAMP.length - 1], shape: 'ramp', ramp: MEETINGS_RAMP },
    { key: 'meetings-none', label: 'No meetings found', color: MEETINGS_NONE, shape: 'box' },
  ]
}

/*
 * #3202 (owner, 11 Dec 2026: "we need the colors to be weighted ... otherwise it will always look skewed. Put details of the
 * calculation in the (i), not on the legend"): the meetings ramps shade an area by the SHARE of its recorded meetings that
 * were on the topic (topic meetings / recorded meetings, the same governments and the same years), never by the raw count,
 * which ranks our recording coverage (CLAUDE.md, "Trends Are Shares"; AGENTS.md, "Prove every claim", #2708).
 */

/** Fewer recorded meetings than this and an area's share is not compared (CLAUDE.md, "Trends Are Shares"). */
export const SHARE_MIN_RECORDED = 20
/** Fewer meetings on the topic than this and an area's share is not compared. */
export const SHARE_MIN_TOPIC = 3

/** `share`: comparable. `few_recorded` / `few_topic`: below the floor. `none`: nothing recorded. `unknown`: no denominator served. */
export type ShareCase = 'share' | 'few_recorded' | 'few_topic' | 'none' | 'unknown'

export interface AreaShare {
  /** Meetings on the topic (the real count). */
  topic: number
  /** Recorded meetings, or null when the denominator wasn't served. */
  recorded: number | null
  /** topic / recorded (0..1) where comparable, else null. */
  share: number | null
  case: ShareCase
}

/** One area's share from its real counts. Never a share below the floor; never a share without a served denominator. */
export function areaShare(topic: number | null | undefined, recorded: number | null | undefined): AreaShare {
  const t = Math.max(0, topic ?? 0)
  if (recorded == null) return { topic: t, recorded: null, share: null, case: t > 0 ? 'unknown' : 'none' }
  // A topic meeting is a recorded meeting: the denominator is never below the numerator (same catalog, #2596).
  const r = Math.max(0, recorded, t)
  if (r <= 0) return { topic: t, recorded: r, share: null, case: 'none' }
  if (r < SHARE_MIN_RECORDED) return { topic: t, recorded: r, share: null, case: 'few_recorded' }
  if (t < SHARE_MIN_TOPIC) return { topic: t, recorded: r, share: null, case: 'few_topic' }
  return { topic: t, recorded: r, share: t / r, case: 'share' }
}

/** True when the scope has a served denominator at all (else the map falls back to the raw count and says so). */
export const sharesServed = (shares: Iterable<AreaShare>): boolean => [...shares].some((s) => s.recorded != null)

export interface ShareScale {
  /** The comparable shares in the scope, lowest first. */
  sorted: number[]
}

/** The comparable shares of the scope (the ramp ranks across them), or null with none. */
export function shareScale(shares: Iterable<AreaShare>): ShareScale | null {
  const xs = [...shares].flatMap((s) => (s.case === 'share' && s.share != null ? [s.share] : [])).sort((a, b) => a - b)
  return xs.length ? { sorted: xs } : null
}

/**
 * An area's fill on a share ramp: its rank among the scope's comparable shares, lowest the lightest step and highest the
 * darkest (ties share a step), so one outlier never washes the rest into the lightest step; plain below the floor. The key
 * says only "lower → higher"; the hover gives each place's own share.
 */
export function shareFill(s: AreaShare | undefined, scale: ShareScale | null, ramp: readonly string[] = NO_SIDE_RAMP): string {
  if (!s || s.case !== 'share' || s.share == null || !scale) return MEETINGS_NONE
  const steps = ramp.length
  const n = scale.sorted.length
  if (n <= 1) return ramp[Math.floor(steps / 2)]!
  const below = scale.sorted.filter((x) => x < s.share!).length
  return ramp[Math.min(steps - 1, Math.round((below / (n - 1)) * (steps - 1)))]!
}

/** A share as a percentage: one decimal under 10% ("4.6%"), whole above ("13%"). */
export function sharePct(x: number): string {
  const p = x * 100
  return p < 10 ? `${p.toFixed(1)}%` : `${Math.round(p)}%`
}

/** The hover line for an area on a share map, from its real counts. Null with nothing recorded and nothing on the topic. */
export function shareLine(s: AreaShare, subject: string): string | null {
  const meet = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`
  switch (s.case) {
    case 'share':
      return `${fmt(s.topic)} of ${meet(s.recorded!)} we recorded were on ${subject} (${sharePct(s.share!)}).`
    case 'few_recorded':
      return `${s.topic > 0 ? `${meet(s.topic)} on ${subject}; ` : ''}too few recorded meetings here (${fmt(s.recorded!)}) to compare.`.replace(/^./, (c) => c.toUpperCase())
    case 'few_topic':
      return `${fmt(s.topic)} of ${meet(s.recorded!)} we recorded were on ${subject}: too few to compare.`
    case 'unknown':
      return `${meet(s.topic)} on ${subject}.`
    default:
      return null
  }
}

/** The key's plain row for an area left unshaded below the floor (or with nothing recorded). */
export const SHARE_PLAIN_KEY: LegendItem = { key: 'share-plain', label: 'Too few meetings to compare', color: MEETINGS_NONE, shape: 'box' }

/** The share ramp's key: short and plain (the measure, floor and counts are behind the ⓘ, `shareBasis`). */
export function shareKey(subject: string, o: { ramp?: readonly string[]; plain?: boolean } = {}): LegendItem[] {
  const ramp = o.ramp ?? NO_SIDE_RAMP
  return [
    { key: 'meetings-ramp', label: `Share of meetings on ${subject}: lower → higher`, color: ramp[ramp.length - 1]!, shape: 'ramp', ramp },
    ...(o.plain ? [SHARE_PLAIN_KEY] : []),
  ]
}

/**
 * What the map's ⓘ says about the shading (#3202), in one plain sentence (the ⓘ is four plain sentences, #3194): the
 * measure, the years, the floor, and the place's own counts when given. A place below the floor gets its counts and
 * "too few to compare", never a percentage. With `counted` (no denominator served for the scope) it says the map is
 * shaded by the count, which is what is drawn then.
 */
export function shareBasis(subject: string, o: { place?: string | null; topic?: number | null; recorded?: number | null; counted?: boolean } = {}): string {
  if (o.counted) return `Other places are shaded by how many meetings mentioned ${subject}, darker for more: a count, because we don't have the totals of recorded meetings here to compare them fairly.`
  const sh = o.place && o.recorded != null && o.recorded > 0 && o.topic != null ? areaShare(o.topic, o.recorded) : null
  const own = sh && o.place ? ` (in ${o.place}, ${fmt(sh.topic)} of ${fmt(sh.recorded!)}${sh.case === 'share' ? `, or ${sharePct(sh.share!)}` : ', too few to compare'})` : ''
  return `Other places are shaded by the share of all the meetings we recorded there, every year we have, that mentioned ${subject}${own}: darker means a larger share, and a place stays plain with fewer than ${SHARE_MIN_RECORDED} recorded meetings or ${SHARE_MIN_TOPIC} on ${subject}, too few to compare.`
}

/**
 * #3202: each county's share from the API's `recorded_places` (every government with recorded meetings, with its meetings on
 * the topic), placed on counties exactly as the places are (`rollUpCounties`), so numerator and denominator are the same
 * governments. Null when the denominator isn't served.
 */
export function recordedCountyShares(
  rec: readonly TopicRecordedPlace[] | null | undefined,
  countyIds: ReadonlySet<string>,
  project: (lon: number, lat: number) => [number, number] | null,
  countyAt: (x: number, y: number) => string | null,
): Map<string, AreaShare> | null {
  if (rec == null) return null
  const { byCounty } = rollUpCounties(rec.map((r) => ({ ...r, topic: r.meetings, meetings: r.recorded_meetings })), countyIds, project, countyAt)
  return new Map([...byCounty].map(([id, rs]) => [id, areaShare(rs.reduce((a, r) => a + r.topic, 0), rs.reduce((a, r) => a + r.meetings, 0))] as const))
}
