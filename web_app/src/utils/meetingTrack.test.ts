// The line of marks of one meeting (#5590). Every time here is a test stand-in.
import { describe, expect, it } from 'vitest'
import type { ReelClip } from '../api/reels'
import { clipsOfMeeting, layTrack, meetingStep, numbered, spread, trackEnd, trackTicks, trackTitle } from './meetingTrack'

const clips = (...starts: number[]): ReelClip[] =>
  starts.map((s, i) => ({ reel_id: `m${i}`, kind: 'decision' as const, event_decision_id: `m${i}`, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube' as const, start_seconds: s, end_seconds: s + 40, headline: `Item ${i}` }))
const H = 3600

describe('which moments, and how far the line runs', () => {
  it('numbers the clips in the order they happened, and leaves out one that can’t play', () => {
    const all = numbered([...clips(10, 75), { ...clips(200)[0]!, video_id: null as unknown as string }])
    expect(all.map((m) => [m.n, m.reel.id])).toEqual([[1, 'm0'], [2, 'm1']])
  })
  it('ends with the last clip’s own end, not with the meeting’s, which we don’t have', () => {
    const all = numbered(clips(10, 7500))
    expect(trackEnd(all)).toBe(all[1]!.reel.end)
    expect(trackTitle(all)).toBe('2 moments, from 0:10 to 2:05:00')
    expect(trackTitle(all, 'Jump to a moment')).toBe('Jump to a moment: 0:10 to 2:05:00')
  })
  it('has no line for one moment, or when a start is past 12 hours', () => {
    expect(trackEnd(numbered(clips(10)))).toBeNull()
    expect(trackEnd([])).toBeNull()
    expect(trackEnd(numbered(clips(10, 12 * H)))).not.toBeNull()
    expect(trackEnd(numbered(clips(10, 12 * H + 1)))).toBeNull()
  })
})

describe('the clips Next goes through in a meeting (#5900)', () => {
  const all = numbered(clips(100, 900, 500, 1200)).map((m) => m.reel)
  const of = (id: string) => all.find((r) => r.id === id)!
  // The list holds two of the meeting's decisions and two clips the meeting's own moments don't have (topic minutes).
  const listed = [of('m0'), of('m1'), of('m2'), of('m3'), { ...of('m0'), id: 'other', meetingId: 9 }]
  const moments = [of('m0'), of('m1')]

  it('are the list’s own and the meeting’s other moments, each once', () => {
    expect(clipsOfMeeting(listed, moments, 5, true).map((r) => r.id)).toEqual(['m0', 'm1', 'm2', 'm3'])
    expect(clipsOfMeeting([of('m2')], moments, 5, true).map((r) => r.id)).toEqual(['m2', 'm0', 'm1'])
    expect(clipsOfMeeting([of('m2')], moments, 5, false).map((r) => r.id)).toEqual(['m2'])
    expect(clipsOfMeeting(listed, moments, null, true)).toEqual([])
  })

  it('are walked once each, in the order they happened, and then there is no next one', () => {
    const meeting = clipsOfMeeting(listed, moments, 5, true)
    const walk = (from: (typeof all)[number], way: 1 | -1) => {
      const seen = [from.id]
      for (let on = meetingStep(meeting, from, way, []); on && seen.length < 10; on = meetingStep(meeting, on, way, [])) seen.push(on.id)
      return seen
    }
    expect(walk(of('m0'), 1)).toEqual(['m0', 'm2', 'm1', 'm3'])
    expect(walk(of('m3'), -1)).toEqual(['m3', 'm1', 'm2', 'm0'])
  })
})

describe('where the marks go', () => {
  const gaps = (x: number[]) => x.slice(1).map((v, i) => v - x[i]!)
  it('leaves a mark at its own time when there is room', () => {
    expect(spread([50, 150, 300], 40, 400)).toEqual([50, 150, 300])
  })
  it('moves marks that crowd apart, around the middle of their places, in order and inside the line', () => {
    const x = spread([100, 101, 102], 40, 400)
    expect(x).toEqual([61, 101, 141])
    for (const at of [[0, 0, 0], [398, 399, 400], [10, 12, 200, 201, 390, 400]]) {
      const got = spread(at, 40, 400)
      for (const g of gaps(got)) expect(g).toBeGreaterThanOrEqual(40 - 1e-9)
      expect(got[0]).toBeGreaterThanOrEqual(20)
      expect(got[got.length - 1]).toBeLessThanOrEqual(380)
    }
  })
  it('uses another row when one can’t hold them, so no two marks cover each other', () => {
    const all = numbered(clips(...Array.from({ length: 18 }, (_, i) => 500 + i * 30)))
    const { rows, marks } = layTrack(all, trackEnd(all)!, 44, 326)
    expect(rows).toBe(3)
    marks.forEach((a, i) =>
      marks.slice(i + 1).forEach((b) => {
        if (a.row === b.row) expect(Math.abs(a.x - b.x)).toBeGreaterThanOrEqual(44 - 1e-9)
      }),
    )
    for (const m of marks) expect(m.x - 22 >= -1e-9 && m.x + 22 <= 326 + 1e-9).toBe(true)
  })
  it('writes round times between the two ends, never on top of them', () => {
    expect(trackTicks(45 * 60, 700)).toEqual([600, 1200, 1800, 2400])
    expect(trackTicks(42 * 60, 700)).toEqual([600, 1200, 1800])
    expect(trackTicks(30, 300)).toEqual([])
    for (const [end, width] of [[11 * H, 326], [2 * H, 326], [3 * H, 680]] as const) {
      const t = trackTicks(end, width)
      expect(t.every((s) => ((end - s) / end) * width >= 60 && (s / end) * width >= 60)).toBe(true)
    }
  })
})
