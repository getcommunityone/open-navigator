// Where a topic is moving (#2182): the story screen's availability, headline and status words.
import type { MovingStatus, TopicMovingResponse } from '../api/topicMoving'

type LoadState = 'loading' | 'error' | 'ready'

const fmt = (n: number) => n.toLocaleString('en-US')
const places = (n: number) => `${fmt(n)} ${n === 1 ? 'place' : 'places'}`

export const MOVING_STATUS_LABEL: Record<MovingStatus, string> = {
  acted: 'Acted on',
  active_debate: 'Active debate',
  moving: 'Moving',
  came_up: 'Came up',
}

/** One line under the list: what each status means, so no status is shown without its rule. */
export const MOVING_STATUS_NOTE =
  'Acted on: a council or board adopted or rejected an item on it. Active debate: the public spoke on both sides. Moving: on an agenda and continued, referred or discussed. Came up: mentioned, with no reading of more yet. Read from each meeting’s transcript.'

/** The screen drops out when nothing on the topic came up in the window (listed on the story quality report). */
export function movingAvailability(load: LoadState, data?: TopicMovingResponse | null): 'loading' | 'error' | 'ready' | 'empty' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false || (data.total_places ?? 0) <= 0) return 'empty'
  return 'ready'
}

export function movingHeadline(d: TopicMovingResponse | undefined, topic: string, stateName: string | null): string {
  if (!d || d.total_places <= 0) return `Where ${topic} is moving.`
  const c = d.counts
  const lead = `In the last ${fmt(d.days)} days,`
  const where = stateName ? ` in ${stateName}` : ''
  if (c.acted > 0 || c.active_debate > 0) {
    const parts = [
      c.acted > 0 ? `${places(c.acted)}${where} acted on ${topic}` : '',
      c.active_debate > 0 ? `${c.acted > 0 ? fmt(c.active_debate) : `${places(c.active_debate)}${where}`} ${c.active_debate === 1 ? 'is' : 'are'} in active debate${c.acted > 0 ? '' : ` on ${topic}`}` : '',
    ].filter(Boolean)
    return `${lead} ${parts.join(' and ')}, of ${fmt(d.total_places)} where it came up.`
  }
  if (c.moving > 0) return `${lead} ${places(c.moving)}${where} had ${topic} on the agenda.`
  return `${lead} ${topic} came up in ${places(d.total_places)}${where}; no reading shows an action or a debate yet.`
}
