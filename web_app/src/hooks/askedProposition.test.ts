import { describe, expect, it } from 'vitest'
import { askedProposition } from './useTopicReading'

describe('askedProposition (#2421)', () => {
  it('honours the pick when the topic list is known and has it', () => {
    expect(askedProposition('p2', ['p1', 'p2'], false)).toEqual({ asked: 'p2', foreign: false })
  })
  it('drops a slug from another topic (#2133)', () => {
    expect(askedProposition('x9', ['p1', 'p2'], false)).toEqual({ asked: undefined, foreign: true })
  })
  it('still honours the pick when the list call failed', () => {
    expect(askedProposition('p2', undefined, true)).toEqual({ asked: 'p2', foreign: false })
  })
  it('waits while the list loads, and reads nothing with no pick', () => {
    expect(askedProposition('p2', undefined, false)).toEqual({ asked: undefined, foreign: false })
    expect(askedProposition(undefined, undefined, true)).toEqual({ asked: undefined, foreign: false })
  })
  it('takes All questions only where every question has a colour direction (#2592)', () => {
    const dc = ['data-centers.p1-approve-project', 'data-centers.p3-mitigation']
    expect(askedProposition('all', dc, false)).toEqual({ asked: 'all', foreign: false })
    expect(askedProposition('all', ['bike-lanes.p1-add-lane'], false)).toEqual({ asked: undefined, foreign: true })
  })
})
