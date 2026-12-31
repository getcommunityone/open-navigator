// The words and numbers of /what-people-say (#5567), apart from the drawing so they can be tested. Every number is one the
// API sent: nothing is worked out here beyond adding and dividing.
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import type { PlaceIdentity } from '../../api/places'
import type { TopicQuestionReadings, TopicTownSides } from '../../api/questionReadings'
import { MEETING_TOPICS, type MeetingTopic } from '../../utils/meetingTopics'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { restrictsTopic } from '../../utils/propositionColor'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { STATE_CODES } from '../../lib/usStates'
import { cap, fmt } from '../../utils/stanceGame'
import type { LegendItem } from '../chart/ChartFrame'
import { readingColor } from '../home/readingKey'
import { OPENPUBLICA_NOTE } from '../home/questionReads'

export const SAY_PATH = '/what-people-say'
export const DATA_CENTERS = 'data-centers'
/** The year the topic page counts comments in (CommentMetricsBlock), so both ask for the same numbers. */
export const COMMENT_YEAR = 2026
/** Fewer meetings than this and we give plain counts: no share, and no bar drawn as one (CLAUDE.md, shares). */
export const SHARE_FLOOR = 20
/** The one colour of the subject and company marks: a count, so never a side's green or red. */
export const SAY_TEAL = '#0f766e'

/** The topics with the most quotes lead; a topic is named in plain words, never by one company. */
export const SAY_TOPICS: MeetingTopic[] = ['data-centers', 'license-plate-readers', 'short-term-rentals']
  .flatMap((slug) => MEETING_TOPICS.filter((t) => t.slug === slug))
  .concat(MEETING_TOPICS.filter((t) => !['data-centers', 'license-plate-readers', 'short-term-rentals'].includes(t.slug)))
  .map((t) => (t.slug === 'license-plate-readers' ? { ...t, label: PLAIN_NAMES.lpr } : t))

export const STATE_CHOICES = STATE_CODES.map((code) => ({ code, name: STATE_CODE_TO_NAME[code] ?? code })).sort((a, b) => a.name.localeCompare(b.name))

/** A topic's questions and sides: a state's or the country's, or one town's (#5831). */
export type TopicSides = TopicQuestionReadings | TopicTownSides
type TownGovernments = NonNullable<DataCenterCommentMetrics['town']>

export interface SayScope {
  topic: MeetingTopic
  state: string | null
  stateName: string | null
  /** The town the address names with its state, and its record's id when the address has it. */
  city: string | null
  townId: string | null
  /** The town the page is held to (`atTown`): it, its county and its school boards. Null counts by state, or the country. */
  town: { id: string; name: string } | null
}

/** What the URL picks. A topic or state we don't know is the default, and the page's words are made from this alone. */
export function sayScope(sp: Pick<URLSearchParams, 'get'>): SayScope {
  const code = (sp.get('state') ?? '').trim().toUpperCase()
  const state = STATE_CHOICES.find((s) => s.code === code) ?? null
  const topic = SAY_TOPICS.find((t) => t.slug === sp.get('topic')) ?? SAY_TOPICS[0]!
  const city = (state && sp.get('city')?.trim()) || null
  return { topic, state: state?.code ?? null, stateName: state?.name ?? null, city, townId: (city && sp.get('town')?.trim()) || null, town: null }
}

/** A name without what a record adds in brackets: "Nashville (Metro Nashville and Davidson County)". */
const plainName = (name: string): string => name.split(' (')[0]!

/** The scope held to the town the address names, once its record is read. Every word then comes from the record. A town we have
 *  no record of leaves the state, and the page says so. */
export function atTown(s: SayScope, place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name' | 'state_code'> | null | undefined): SayScope {
  if (!s.city || !place?.state_code) return s
  const name = plainName(place.name)
  return { ...s, state: place.state_code, stateName: STATE_CODE_TO_NAME[place.state_code] ?? place.state_code, city: name, townId: place.jurisdiction_id, town: { id: place.jurisdiction_id, name } }
}

/** "Athens, Alabama", "Alabama", or null for the whole country. */
export const placeWords = (s: Pick<SayScope, 'town' | 'stateName'>): string | null => (s.town ? `${s.town.name}, ${s.stateName}` : s.stateName)

const listed = (parts: string[]): string => (parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}` : (parts[0] ?? ''))

/** Whose meetings a town's count is made of: "Athens, Limestone County and 2 school districts". Empty when it has no
 *  government on our record. */
export function governmentsWords(t: TownGovernments): string {
  const boards = t.governments.filter((g) => g.jurisdiction_type === 'school_district')
  const rest = t.governments.filter((g) => g.jurisdiction_type !== 'school_district').map((g) => g.name)
  return listed([...rest, ...(boards.length > 1 ? [`${fmt(boards.length)} school districts`] : boards.map((b) => b.name))])
}

/** What a city's list of governments can leave out, or null: a town or a county is never in two counties. */
export const cityCountyNote = (t: TownGovernments): string | null =>
  t.governments.some((g) => g.jurisdiction_type === 'city')
    ? 'A city can lie in more than one county. We count another county only when census figures by ZIP code show that some of the city’s residents live there, so a small part of a city can be missed.'
    : null

export function sayHref(topic: string, state?: string | null, city?: string | null, townId?: string | null): string {
  const q = new URLSearchParams({ topic })
  if (state) q.set('state', state)
  if (state && city) q.set('city', city)
  if (state && city && townId) q.set('town', townId)
  return `${SAY_PATH}?${q}`
}

export const scopeLabel = (s: SayScope): string => `${s.topic.label} · ${placeWords(s) ?? 'National'}`

export const fmtShare = (share: number): string => `${Math.round(share * 100)}% of speakers`

export const count = (n: number, one: string, many = `${one}s`): string => `${fmt(n)} ${n === 1 ? one : many}`

/** "Restrict short-term rentals?" from the API's lower-case phrase, without the examples in its brackets. */
export function asQuestion(label: string): string {
  const t = label.replace(/\s*\([^)]*\)/g, '').trim()
  return `${cap(t)}${/[?.!]$/.test(t) ? '' : '?'}`
}

export interface SayCounts {
  /** [number, what it counts], in reading order. */
  parts: [string, string][]
  /** What is counted, when it isn't every speaker: one question's speakers. */
  note: string | null
  how: string
}

const HOW_COMMENTS =
  'Each speaker is counted once a meeting, from the captions of our recordings, when their comment is about a data center. Someone who spoke at two meetings counts twice. We have not recorded every meeting, so these are the ones we have read, not all there were.'

/** How many people, meetings and governments: the numbers the topic page and the map's topic view print. */
export function sayCounts(slug: string, m: DataCenterCommentMetrics | undefined, d: TopicSides | undefined): SayCounts | null {
  if (slug === DATA_CENTERS) {
    if (!m || m.comments <= 0) return null
    return {
      parts: [
        [fmt(m.comments), m.comments === 1 ? 'speaker' : 'speakers'],
        [fmt(m.meetings), m.meetings === 1 ? 'meeting' : 'meetings'],
        [fmt(m.governments), m.governments === 1 ? 'local government' : 'local governments'],
      ],
      note: null,
      how: HOW_COMMENTS,
    }
  }
  if (!d?.available || !d.question_label) return null
  const s = d.sides_by_question?.[d.question]
  const speakers = (d.totals?.public_speakers_for ?? 0) + (d.totals?.public_speakers_against ?? 0)
  const meetings = d.sided_by_question?.[d.question] ?? 0
  if (!s || speakers <= 0 || meetings <= 0) return null
  return {
    parts: [
      [fmt(speakers), speakers === 1 ? 'speaker who took a side' : 'speakers who took a side'],
      [fmt(meetings), meetings === 1 ? 'meeting' : 'meetings'],
      [fmt(s.governments ?? 0), s.governments === 1 ? 'local government' : 'local governments'],
    ],
    note: `On one question: ${asQuestion(d.question_label)}`,
    how: `AI read the meetings, and it makes mistakes. These are the public speakers who took a side on this question. Someone who spoke at two meetings counts twice.${d.totals?.includes_openpublica ? ` ${OPENPUBLICA_NOTE}` : ''}`,
  }
}

/** The line in the count's place when there is none. The data center count is one year of our own recordings, while the sides are
 *  every year and Open Publica's too: "on record" is said only when we know both are empty. */
export function noneLine(s: Pick<SayScope, 'topic' | 'town' | 'stateName'>, m: DataCenterCommentMetrics | undefined, d: TopicSides | undefined): string {
  const where = placeWords(s)
  const none = `We don’t have any speakers on ${s.topic.label.toLowerCase()}${where ? ` in ${where}` : ''}`
  const onlyTheYear = s.topic.slug === DATA_CENTERS && !(d?.available && sideRows(d).length === 0)
  return onlyTheYear ? `${none} from our own recordings in ${m?.year ?? COMMENT_YEAR}.` : `${none} on record yet.`
}

/** "2,297 speakers at 430 meetings of 149 local governments". */
export const countsLine = (c: SayCounts): string => {
  const [a, b, g] = c.parts.map(([n, w]) => `${n} ${w}`)
  return `${a} at ${b} of ${g}`
}

/** Home's banner: the topic, its count and what came up most. Null when we hold no count. */
export function bannerLine(m: DataCenterCommentMetrics | undefined): string | null {
  if (!m || m.comments <= 0) return null
  const top = topWords(m.concerns ?? [])
  return `Data centers: ${count(m.comments, 'speaker')} at ${count(m.meetings, 'meeting')} in ${m.year ?? COMMENT_YEAR}.${top ? ` ${top} came up most.` : ''}`
}

interface Counted {
  label: string
  count: number
}

/** The ones with the highest count: one, or two or more when they are level. */
function leaders(items: readonly Counted[]): Counted[] {
  const max = Math.max(0, ...items.map((i) => i.count))
  return items.filter((i) => i.count === max && max > 0)
}

/** The top one's name, or both names when two are level. Null when nothing was counted, or three or more are level.
 *  A company keeps its capital in the middle of a sentence; a subject doesn't. */
export function topWords(items: readonly Counted[], names = false): string | null {
  const top = leaders(items)
  if (top.length === 0 || top.length > 2) return null
  return top.map((t, i) => (i === 0 || names ? t.label : t.label.charAt(0).toLowerCase() + t.label.slice(1))).join(' and ')
}

export function concernsTitle(m: DataCenterCommentMetrics): string {
  const top = topWords(m.concerns)
  const year = m.year ?? COMMENT_YEAR
  if (!top) return `What ${count(m.comments, 'speaker')} brought up in ${year}`
  const level = leaders(m.concerns)
  return `${top} came up most: ${fmt(level[0]!.count)}${level.length > 1 ? ' each' : ''} of ${count(m.comments, 'speaker')} in ${year}`
}

export function companiesTitle(m: DataCenterCommentMetrics): string {
  const top = topWords(m.companies, true)
  const year = m.year ?? COMMENT_YEAR
  if (!top) return `Companies that ${count(m.comments, 'speaker')} named in ${year}`
  const level = leaders(m.companies)
  return `${top} ${level.length > 1 ? 'were' : 'was'} named most: by ${fmt(level[0]!.count)}${level.length > 1 ? ' each' : ''} of ${count(m.comments, 'speaker')} in ${year}`
}

export interface SideRow {
  slug: string
  question: string
  forLabel: string
  againstLabel: string
  onlyFor: number
  both: number
  onlyAgainst: number
  sided: number
  forColor: string
  againstColor: string
}

export const BOTH_COLOR = readingColor('neutral')

/** One row a question. The question the line at the top counts leads, so the chart's title and that line give the same meetings;
 *  then the most sided first. A question nobody took a side on is left out. */
export function sideRows(d: TopicSides | undefined): SideRow[] {
  return (d?.questions ?? [])
    .flatMap((q) => {
      const s = d!.sides_by_question?.[q.slug]
      const onlyFor = s?.public_for ?? 0
      const both = s?.public_both ?? 0
      const onlyAgainst = s?.public_against ?? 0
      const sided = onlyFor + both + onlyAgainst
      if (sided === 0) return []
      const restrict = restrictsTopic(q.slug)
      return [{
        slug: q.slug, question: asQuestion(q.label), forLabel: q.for_label ?? 'For', againstLabel: q.against_label ?? 'Against',
        onlyFor, both, onlyAgainst, sided, forColor: readingColor('for', false, restrict), againstColor: readingColor('against', false, restrict),
      }]
    })
    .sort((a, b) => Number(b.slug === d!.question) - Number(a.slug === d!.question) || b.sided - a.sided)
}

/** What the first row says, as a count of the meetings we read. Never a word about a place. */
export function sidesTitle(rows: readonly SideRow[]): string {
  const r = rows[0]
  if (!r) return 'Which side public speakers took'
  const max = Math.max(r.onlyFor, r.both, r.onlyAgainst)
  const at = `At ${fmt(max)} of ${count(r.sided, 'meeting')}, public speakers`
  if ([r.onlyFor, r.both, r.onlyAgainst].filter((v) => v === max).length > 1) return `Which side public speakers took at ${count(r.sided, 'meeting')}`
  if (max === r.both) return `${at} spoke on both sides`
  return `${at} who took a side all took the same one: “${max === r.onlyFor ? r.forLabel : r.againstLabel}”`
}

/** The key names every colour drawn. Where one question's "for" is drawn in the other's "against" colour, by its words. */
export function sidesLegend(rows: readonly SideRow[]): LegendItem[] {
  const both: LegendItem = { key: 'both', label: 'Both sides spoke', color: BOTH_COLOR }
  if (new Set(rows.map((r) => r.forColor)).size <= 1 && rows[0])
    return [{ key: 'for', label: 'Only speakers for it', color: rows[0].forColor }, both, { key: 'against', label: 'Only speakers against it', color: rows[0].againstColor }]
  return [
    ...rows.flatMap((r) => [
      { key: `${r.slug}-for`, label: r.forLabel, color: r.forColor },
      { key: `${r.slug}-against`, label: r.againstLabel, color: r.againstColor },
    ]),
    both,
  ]
}

/** A circle at least this big holds its own name; a smaller one has it underneath. */
export const NAME_FITS = 56

export interface PlacedCircle {
  key: string
  x: number
  y: number
  /** The drawn circle: its area is the count's. */
  r: number
  /** Half the room it keeps, label included. */
  room: number
}

/**
 * Circles side by side, the biggest in the middle, each on the first free spot of a spiral. The same counts always give the
 * same picture. Shrinks them all together until they fit.
 */
export function placeCircles(items: readonly { key: string; count: number }[], w: number, h: number): PlacedCircle[] {
  const sorted = [...items].filter((i) => i.count > 0).sort((a, b) => b.count - a.count)
  const max = sorted[0]?.count ?? 0
  for (let big = Math.min(w, h) * 0.24; big > 20; big *= 0.93) {
    const done: PlacedCircle[] = []
    for (const it of sorted) {
      const r = big * Math.sqrt(it.count / max)
      // Under a small circle: two lines of its name, and never less than a finger's width.
      const room = (r >= NAME_FITS ? r : Math.max(r + 22, 54)) + 3
      for (let t = 0; t < 2600; t++) {
        const a = t * 0.31
        const x = w / 2 + Math.cos(a) * t * 0.16 * (w / h)
        const y = h / 2 + Math.sin(a) * t * 0.16
        if (x < room || x > w - room || y < room || y > h - room) continue
        if (done.some((d) => Math.hypot(d.x - x, d.y - y) < d.room + room)) continue
        done.push({ key: it.key, x, y, r, room })
        break
      }
    }
    if (done.length < sorted.length) continue
    // In the middle of the picture, whatever shape the spiral gave.
    const mid = (lo: number[], hi: number[]) => (Math.min(...lo) + Math.max(...hi)) / 2
    const dx = w / 2 - mid(done.map((d) => d.x - d.room), done.map((d) => d.x + d.room))
    const dy = h / 2 - mid(done.map((d) => d.y - d.room), done.map((d) => d.y + d.room))
    return done.map((d) => ({ ...d, x: d.x + dx, y: d.y + dy }))
  }
  return []
}
