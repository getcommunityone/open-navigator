// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { Moment } from '../api/reelMap'
import { between, circleSize, fullName, hasRoom, lineWidth, MOST_CIRCLES, officialWeb, shortName, shortRole, spot, webTitle, wordsAbove } from './officialWeb'

type Official = NonNullable<Moment['officials']>[number]
const m = (id: string, ...officials: Official[]): Moment => ({
  reel_id: id, kind: 'decision' as const, event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube' as const, start_seconds: 10, end_seconds: 50, headline: `Item ${id}`, officials,
})
const member = (name: string): Official => ({ name, role: 'Council member', heard: true })
const [ann, bo, cy, di] = ['Ansel', 'Bostwick', 'Cyrano', 'Dimmock'].map(member) as [Official, Official, Official, Official]
const mayor: Official = { name: 'Eve Mayberry', role: 'Mayor', heard: false }
const office: Official = { name: null, role: 'Council member', heard: false }
const title = (...all: Moment[]) => webTitle(officialWeb(all), all.length)

describe('who is joined to whom', () => {
  it('joins two people once, by the decisions both spoke on, and no one who only shares the meeting', () => {
    const web = officialWeb([m('a', ann, bo), m('b', ann, bo, cy), m('c', di)])
    expect(web.ties.map((t) => [t.a.name, t.b.name, t.moments.map((x) => x.event_decision_id)])).toEqual([
      ['Ansel', 'Bostwick', ['a', 'b']], ['Ansel', 'Cyrano', ['b']], ['Bostwick', 'Cyrano', ['b']],
    ])
    expect(web.shared).toBe(2)
  })
  it('keeps an office with no name out of the picture: one can stand for several people', () => {
    const web = officialWeb([m('a', ann, office), m('b', office)])
    expect(web.ring.map((p) => p.name)).toEqual(['Ansel'])
    expect(web.offices.map((p) => [p.role, p.moments.length])).toEqual([['Council member', 2]])
    expect([web.ties, web.shared]).toEqual([[], 0])
  })
  it('draws nine at most, the ones on most decisions, and hands back the rest for the list', () => {
    const many = Array.from({ length: 11 }, (_, i) => member(`Tester${String.fromCharCode(97 + i)}`))
    const web = officialWeb([m('a', ...many), m('b', many[10]!)])
    expect([web.ring.length, web.more.length]).toEqual([MOST_CIRCLES, 2])
    expect(web.ring.map((p) => p.name)).toContain('Testerk')
    // No line goes to someone who isn't drawn.
    const drawn = new Set(web.ring.map((p) => p.key))
    expect(web.ties.every((t) => drawn.has(t.a.key) && drawn.has(t.b.key))).toBe(true)
  })
})

describe('where each circle goes', () => {
  it('puts the one who leads at the top, and next to each the person they share most with', () => {
    const web = officialWeb([m('a', ann, bo, mayor), m('b', ann, cy), m('c', ann, cy), m('d', mayor, bo), m('e', ann, bo)])
    expect(web.ring.map((p) => p.name)).toEqual(['Eve Mayberry', 'Bostwick', 'Ansel', 'Cyrano'])
  })
  it('is the same each time, spread evenly from the top, with two side by side', () => {
    const all = [m('a', ann, bo, cy), m('b', cy, di)]
    expect(officialWeb(all)).toEqual(officialWeb(all))
    expect([0, 1, 2, 3].map((i) => spot(i, 4))).toEqual([{ x: 50, y: 0 }, { x: 100, y: 50 }, { x: 50, y: 100 }, { x: 0, y: 50 }])
    expect([spot(0, 2), spot(1, 2)]).toEqual([{ x: 0, y: 50 }, { x: 100, y: 50 }])
    expect(between({ x: 0, y: 50 }, { x: 100, y: 50 }, 0.25)).toEqual({ x: 25, y: 50 })
  })
  it('puts words on the outside of the ring, and leaves a number out where it would cover a circle or a name', () => {
    expect([wordsAbove(0, 5), wordsAbove(100, 5), wordsAbove(50, 2)]).toEqual([true, false, false])
    const circles = [{ x: 50, y: 0, size: 60 }, { x: 0, y: 100, size: 60 }, { x: 100, y: 100, size: 60 }]
    expect(hasRoom({ x: 50, y: 50 }, circles, 240, 240)).toBe(true)
    expect(hasRoom({ x: 50, y: 10 }, circles, 240, 240)).toBe(false)
    expect(hasRoom({ x: 5, y: 124 }, circles, 240, 240)).toBe(false)
  })
  it('sizes a circle by its area, never smaller than a finger needs, and a line by its decisions', () => {
    expect([circleSize(4, 4, 3), circleSize(3, 4, 3), circleSize(1, 40, 3), circleSize(4, 4, 9)]).toEqual([64, 55, 44, 54])
    expect([lineWidth(4, 4, 3), lineWidth(2, 4, 3), lineWidth(1, 40, 3), lineWidth(1, 1, 3), lineWidth(4, 4, 20)]).toEqual([8, 4, 1.5, 2.5, 5])
  })
})

describe('what the title says, from the counts', () => {
  it('names a pair only when no other pair spoke together as often', () => {
    expect(title(m('a', ann, bo, cy), m('b', ann, bo), m('c', cy))).toBe('Ansel and Bostwick spoke on the most decisions together: 2 of 3')
    expect(title(m('a', ann, bo), m('b', bo, cy), m('c', cy))).toBe('3 officials spoke, at least two on 2 of 3 decisions')
    expect(title(m('a', ann, bo), m('b', bo, cy))).toBe('3 officials spoke, at least two on each of these 2 decisions')
  })
  it('says it plainly for two people, for one decision, and when no two share one', () => {
    expect(title(m('a', ann, bo), m('b', ann, bo))).toBe('Ansel and Bostwick spoke on the same 2 decisions')
    expect(title(m('a', ann, bo), m('b', ann))).toBe('Ansel and Bostwick both spoke on 1 of 2 decisions')
    expect(title(m('a', ann, bo, cy))).toBe('3 officials spoke on this decision')
    expect(title(m('a', ann), m('b', bo))).toBe('2 officials spoke, no two on the same decision')
  })
  it('counts everyone named, drawn or not', () => {
    const many = Array.from({ length: 11 }, (_, i) => member(`Tester${String.fromCharCode(97 + i)}`))
    expect(title(m('a', ...many), m('b'))).toBe('11 officials spoke, at least two on 1 of 2 decisions')
  })
})

it('calls someone on the town’s list by name, and a name as heard with the office', () => {
  const listed = { name: 'Ann B. Test Jr.', role: 'Mayor', heard: false }
  const heard = { name: 'N. Sample', role: 'Council president', heard: true }
  expect([listed, heard].map(shortName)).toEqual(['Test', 'N. Sample'])
  expect([listed, heard].map(fullName)).toEqual(['Ann B. Test Jr.', 'Council president N. Sample'])
  expect(['Council member', 'Mayor'].map(shortRole)).toEqual(['Council', 'Mayor'])
})
