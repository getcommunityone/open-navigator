/**
 * #2420: the one measure behind the home page's data-centers shape map, at both levels. A state's national colour and its
 * counties' colours after the drill are computed here from the same readings (`readingKey`'s `areaMeasure`), so a state
 * the national map coloured can never turn into "no public comments took a side" on the way in. Pure (no component
 * imports), so the rule is tested without rendering a map.
 */
import { bandSides, speakersOf, type Stance, type StanceCounts } from '../../utils/boxSplit'
import { meetingColor } from '../../lib/dotMatrix'
import type { TopicAreaReading, TopicCompare, TopicNeutral } from '../../api/topics'
import { BOX_COLORS, MEETING_GREYS, OFFICIAL_COLORS, leanFill, officialBands } from './storyColors'
import type { StateStance } from './StoryStatesMap'
import {
  NOT_CHECKED,
  areaReading,
  compareReading,
  placeReading,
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
  const grey = meetingColor(i.meetings, i.maxMeetings, MEETING_GREYS, BOX_COLORS.meetings)
  return sides.map((side, k) => {
    if (side) return side === 'for' || side === 'against' ? readingColor(side, st?.readingThin === true, i.restrict) : BOX_COLORS[side]
    if (i.meetings > 0 && i.hasStance && officials[k]) return OFFICIAL_COLORS[officials[k]!]
    if (i.meetings > 0) return i.hasStance ? leanFill(st, grey) : meetingColor(i.meetings, i.maxMeetings, MEETING_GREYS, BOX_COLORS.meetings)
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

/** The values of every ranked area, largest first, as 0..1 bar heights, and where `id` sits among them (a tiny strip). */
export function rankStrip(values: ReadonlyMap<string, number>, id: string): { bars: number[]; at: number } | null {
  const ranked = [...values].filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
  if (ranked.length < 2) return null
  const max = ranked[0]![1]
  return { bars: ranked.map(([, v]) => v / max), at: ranked.findIndex(([k]) => k === id) }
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
  split: string | null
  rank: string | null
  line: string | null
}

/** The callout card's words from real counts (Data Explorer style: name, big value, rank). */
export function calloutFor(c: CalloutInput): Callout {
  const noun = c.unit === 'meetings' ? 'meetings' : 'speakers'
  const has = c.sided > 0
  const parts = [c.against > 0 ? `${fmt(c.against)} against` : null, c.for > 0 ? `${fmt(c.for)} for` : null].filter(Boolean)
  return {
    title: c.name,
    value: has ? fmt(c.sided) : '—',
    label: has ? (c.unit === 'meetings' ? `${noun} where the public took a side` : `${noun} who took a side`) : 'no side on record',
    split: has && parts.length ? parts.join(' · ') : null,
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

/** An area's fill as `n` slices (a county on the comments layer), or null where it has no side to draw. */
export function areaSlotColours(m: AreaMeasure, restrict: boolean, n = SLOTS): string[] | null {
  if (m.notChecked) return new Array<string>(n).fill(NOT_CHECKED.fill)
  if (m.squares) return bandSides(m.squares, n).map((s) => (s ? (s === 'for' || s === 'against' ? readingColor(s, false, restrict) : BOX_COLORS[s]) : BOX_COLORS.none))
  if (m.fill === 'for' || m.fill === 'against') return new Array<string>(n).fill(readingColor(m.fill, m.thin, restrict))
  if (m.fill === 'neutral') return new Array<string>(n).fill(BOX_COLORS.neutral)
  return null
}

/** A speaker split (a v1 topic's county, from its governments' counted speakers) as `n` slices, or null with no speakers. */
export function countsSlotColours(c: StanceCounts, n = SLOTS): string[] | null {
  if (speakersOf(c) <= 0) return null
  return bandSides(c, n).map((s) => (s ? BOX_COLORS[s] : BOX_COLORS.none))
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

/** One county's fill on the drilled state's Comments view, and whose reading it is. */
export interface CountyFill {
  /** One solid colour. */
  colour: string
  /** True when the county's own readings reach the rule; false when it shows its state's national colour. */
  own: boolean
}

/**
 * #2431 (owner: "Counties should be color coded by state on comments"): every county of the drilled state has a fill on the
 * states' own scale. A county whose readings reach the rule takes its own colours; any other takes its state's national
 * colours, so the drilled map is never blank or white. Pure; the ids are the state's county feature ids.
 */
export function countyFills(ids: readonly string[], own: ReadonlyMap<string, readonly string[]>, state: string, restrict = false): Map<string, CountyFill> {
  const out = new Map<string, CountyFill>()
  for (const id of ids) {
    const c = own.get(id)
    out.set(id, c ? { colour: solidColour(c, restrict), own: true } : { colour: state, own: false })
  }
  return out
}

/**
 * Which counties carry their own reading and which show the state's: "6 of 67 counties carry their own reading; the other 61
 * show Alabama's colour." Null when there is nothing to say (no counties, or all of them carry their own).
 */
export function countySourceNote(stateName: string, fills: ReadonlyMap<string, CountyFill>): string | null {
  const total = fills.size
  const own = [...fills.values()].filter((f) => f.own).length
  if (total === 0 || own === total) return null
  if (own === 0) return `No county has a reading of its own yet; every county shows ${stateName}'s overall lean, drawn pale.`
  return `${fmt(own)} of ${fmt(total)} counties carry their own reading (solid); the other ${fmt(total - own)} show ${stateName}'s overall lean (pale).`
}

/** #2441: a county showing its state's colour is drawn pale, so it never reads as a reading of its own ("why is this all green"). */
export const INHERITED_OPACITY = 0.4

/** The fill opacity of a county on the drilled Comments view: full for its own reading, pale for its state's. */
export function countyFillOpacity(fill?: CountyFill | null): number {
  return fill && !fill.own ? INHERITED_OPACITY : 1
}

/** The callout's sentence for a county with no reading of its own, so the card says whose colour it shows. */
export const sharedColourLine = (stateName: string): string => `No reading of its own here; the colour is ${stateName}'s.`

/** A viewBox of exactly `aspect` (width over height) around a bounding box, grown by `pad` each side, never under `minW` wide. */
export function fitFrame(b: [number, number, number, number], aspect: number, pad = 0.14, minW = 60): [number, number, number, number] {
  let w = Math.max(minW, (b[2] - b[0]) * (1 + pad * 2))
  let h = Math.max(minW / aspect, (b[3] - b[1]) * (1 + pad * 2))
  if (w / h < aspect) w = h * aspect
  else h = w / aspect
  return [(b[0] + b[2]) / 2 - w / 2, (b[1] + b[3]) / 2 - h / 2, w, h]
}
