// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { TopicMeeting } from '../api/topics'
import { youtubeClipEmbedUrl } from '../lib/youtubeEmbed'
import { clipWindow, reelCandidate, swipeAction, type Turn } from './reels'

const turn = (start_seconds: number, end_seconds: number | null, text: string | null = 'words'): Turn => ({ start_seconds, end_seconds, text })

describe('a reel’s clip', () => {
  it('runs from the moment to the end of whole turns, within a minute', () => {
    expect(clipWindow([turn(0, 30), turn(30, 50), turn(50, 200)], 10)).toEqual({ start: 10, end: 50 })
  })
  it('cuts a long turn at a minute', () => {
    expect(clipWindow([turn(0, 500)], 100)).toEqual({ start: 100, end: 160 })
  })
  it('is no clip without a recorded end, with held-back words, or when too short', () => {
    expect(clipWindow([turn(0, null)], 10)).toBeNull()
    expect(clipWindow([turn(0, 90, null)], 10)).toBeNull()
    expect(clipWindow([turn(0, 20), turn(20, 90, null)], 10)).toBeNull()
    expect(clipWindow([], 10)).toBeNull()
  })
  it('embeds the source video with its start and end', () => {
    expect(youtubeClipEmbedUrl('abcdefghijk', 10, 50)).toContain('/embed/abcdefghijk?autoplay=1&rel=0&playsinline=1&start=10&end=50')
  })
})

describe('which meetings can be a reel', () => {
  const m = { video_id: 'abcdefghijk', meeting_url: '/meetings/5', excerpt: 'a <mark>topic</mark>', start_seconds: 9, title: 'Council', jurisdiction_name: 'Testville', state_code: 'AL' } as TopicMeeting
  it('needs a moment, a passage, a YouTube recording and a meeting page', () => {
    expect(reelCandidate(m, 's', 'S')).toMatchObject({ meetingId: 5, meetingUrl: '/meetings/5?t=9' })
    for (const bad of [{ start_seconds: null }, { excerpt: null }, { video_id: 'openpublica:1' }, { meeting_url: null }]) {
      expect(reelCandidate({ ...m, ...bad }, 's', 'S')).toBeNull()
    }
  })
  it('never takes a school meeting', () => {
    expect(reelCandidate({ ...m, jurisdiction_name: 'Testville School District' }, 's', 'S')).toBeNull()
    expect(reelCandidate({ ...m, title: 'Board of Education' }, 's', 'S')).toBeNull()
  })
})

describe('swipes', () => {
  it('right follows, left skips, up and down move, a nudge does nothing', () => {
    expect([swipeAction(120, 0), swipeAction(-120, 0), swipeAction(0, -120), swipeAction(0, 120), swipeAction(20, 20)]).toEqual(['follow', 'skip', 'next', 'previous', null])
  })
})
