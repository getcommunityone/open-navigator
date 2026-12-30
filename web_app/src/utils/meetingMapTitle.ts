import type { MeasureId } from './meetingMeasures'
import { pct } from './meetingMeasures'
import type { MeetingTopic } from './meetingTopics'

/** What happened most often in the places at the top, in plain words. "Came up" has its own sentence. */
const HAPPENED: Record<Exclude<MeasureId, 'came_up'>, string> = {
  for: 'the public spoke for',
  against: 'the public spoke against',
  both: 'the public spoke both ways',
  none: 'the public took no side',
  passed: 'votes passed',
  failed: 'votes failed',
}

/** The same sides after "no public speaker …". */
const SPOKE: Partial<Record<MeasureId, string>> = { for: 'spoke for', against: 'spoke against', both: 'spoke both ways' }

export interface MapTitleInput {
  topic: Pick<MeetingTopic, 'label' | 'singular'>
  /** The question picked, as the list words it without its question mark; null for the whole topic. */
  question?: string | null
  measure: MeasureId
  /** The place with the largest share; null when no place has enough on record. */
  top: { name: string; value: number } | null
  /** How many places share the largest figure. */
  tied: number
  /** What the map is split into. */
  among: 'states' | 'counties'
  /** The map's own place: "Alabama", "the United States". */
  place: string
  /** No public speaker took the side picked, anywhere. */
  nobody?: boolean
}

const inPlace = (name: string) => (name === 'District of Columbia' ? 'the District of Columbia' : name)
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/**
 * The takeaway over a topic's meeting map, as a neighbour would say it (#5631): the topic first, then where. The figure is the
 * same share the map colours by; what it is a share of is in the caption and the key.
 */
export function meetingMapTitle(t: MapTitleInput): string {
  const { topic, top, tied, among } = t
  if (t.measure === 'came_up') {
    const come = topic.singular ? 'comes' : 'come'
    if (!top) return `${topic.label}: too few recorded meetings in ${inPlace(t.place)} to compare places`
    if (tied > 1) return `${topic.label} ${come} up most in ${tied} ${among}, in ${pct(top.value)} of meetings each`
    return `${topic.label} ${come} up most in ${top.name} meetings: ${pct(top.value)}`
  }
  // A side is a side on a question, so the question leads when one is picked.
  const about = t.question ? `${capital(t.question)}?` : `${topic.label}:`
  const what = t.question ? capital(HAPPENED[t.measure]) : HAPPENED[t.measure]
  if (t.nobody) return `${about} ${t.question ? 'No' : 'no'} public speaker ${SPOKE[t.measure] ?? 'took a side'} in the meetings we’ve read`
  if (!top) return `${about} ${t.question ? 'Too' : 'too'} little on record in ${inPlace(t.place)} to compare places`
  const of = t.measure === 'passed' || t.measure === 'failed' ? 'votes' : 'the meetings we’ve read'
  if (tied > 1) return `${about} ${what} most often in ${tied} ${among}, ${pct(top.value)} of ${of} in each`
  return `${about} ${what} most often in ${inPlace(top.name)}, ${pct(top.value)} of ${of}`
}
