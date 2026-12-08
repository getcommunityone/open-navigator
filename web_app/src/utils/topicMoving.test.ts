import { describe, expect, it } from 'vitest'
import type { TopicMovingResponse } from '../api/topicMoving'
import { movingAvailability, movingHeadline, MOVING_STATUS_LABEL } from './topicMoving'

const resp = (counts: Partial<TopicMovingResponse['counts']>, o: Partial<TopicMovingResponse> = {}): TopicMovingResponse => {
  const c = { acted: 0, active_debate: 0, moving: 0, came_up: 0, ...counts }
  return {
    topic_id: 100018, topic_slug: 'homelessness-and-shelters', state_code: null, state: null, days: 45, available: true,
    total_places: c.acted + c.active_debate + c.moving + c.came_up, counts: c, places: [], ...o,
  }
}

describe('movingAvailability', () => {
  it('drops the screen when nothing came up in the window', () => {
    expect(movingAvailability('loading')).toBe('loading')
    expect(movingAvailability('error')).toBe('error')
    expect(movingAvailability('ready', resp({}))).toBe('empty')
    expect(movingAvailability('ready', resp({ came_up: 2 }, { available: false }))).toBe('empty')
    expect(movingAvailability('ready', resp({ came_up: 1 }))).toBe('ready')
  })
})

describe('movingHeadline', () => {
  it('national: places that acted or are debating, out of all that took it up', () => {
    expect(movingHeadline(resp({ acted: 9, active_debate: 3, moving: 11, came_up: 51 }), 'homelessness and shelters', null)).toBe(
      'In the last 45 days, 9 places acted on homelessness and shelters and 3 are in active debate, of 74 where it came up.',
    )
  })
  it('a state with only mentions says so plainly', () => {
    expect(movingHeadline(resp({ came_up: 2 }), 'traffic safety', 'Ohio')).toBe(
      'In the last 45 days, traffic safety came up in 2 places in Ohio; no reading shows an action or a debate yet.',
    )
  })
  it('one place, on an agenda', () => {
    expect(movingHeadline(resp({ moving: 1 }), 'traffic safety', 'Ohio')).toBe(
      'In the last 45 days, 1 place in Ohio had traffic safety on the agenda.',
    )
  })
})

describe('labels', () => {
  it('names every status', () => {
    expect(MOVING_STATUS_LABEL).toEqual({ acted: 'Acted on', active_debate: 'Active debate', moving: 'Moving', came_up: 'Came up' })
  })
})
