// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { ReelClip } from '../api/reels'
import { youtubeClipEmbedUrl } from '../lib/youtubeEmbed'
import { MAX_CLIP_SECONDS, interleave, reelFromClip, swipeAction, voteTally } from './reels'

const clip: ReelClip = {
  event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', start_seconds: 10.7, end_seconds: 70.7,
  headline: 'Council approves a test item', outcome: 'Approved', vote_yes: 4, vote_no: 0, jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
}

describe('a served clip as a reel', () => {
  it('maps the record, in whole seconds, with links to the meeting and the decision', () => {
    expect(reelFromClip(clip)).toEqual({
      id: 'd1', videoId: 'abcdefghijk', start: 10, end: 70, headline: 'Council approves a test item', outcome: 'Approved',
      voteYes: 4, voteNo: 0, jurisdictionId: 'testville_1', stateCode: 'AL', townName: 'Testville', place: 'Testville, AL',
      bodyName: 'City Council', date: '2026-01-02', meetingUrl: '/meetings/5?t=10', decisionUrl: '/decisions/d1',
    })
    expect(reelFromClip(clip)!.end - reelFromClip(clip)!.start).toBe(MAX_CLIP_SECONDS)
  })
  it('keeps what the record lacks as null', () => {
    const bare = { ...clip, outcome: null, vote_yes: null, vote_no: null, jurisdiction_id: null, jurisdiction_name: null, state_code: null, body_name: null, meeting_date: null }
    expect(reelFromClip(bare)).toMatchObject({ outcome: null, voteYes: null, voteNo: null, jurisdictionId: null, townName: null, place: '', bodyName: null, date: null })
  })
  it('trims the government type from a town’s name only', () => {
    const name = (jurisdiction_name: string) => reelFromClip({ ...clip, jurisdiction_name })!.townName
    expect(['Testville town', 'Testville borough', 'Testville cdp', 'Testville City city', 'Test County'].map(name)).toEqual([
      'Testville', 'Testville', 'Testville', 'Testville City', 'Test County',
    ])
  })
  it('is no reel when too short or without a video id', () => {
    expect(reelFromClip({ ...clip, end_seconds: 24.9 })).toBeNull()
    expect(reelFromClip({ ...clip, video_id: 'openpublica:1' })).toBeNull()
  })
  it('has a tally only with both counts', () => {
    expect(voteTally(4, 0)).toBe('4–0')
    expect([voteTally(4, null), voteTally(null, 1), voteTally(null, null)]).toEqual([null, null, null])
  })
  it('interleaves lists and takes a clip once', () => {
    const r = (id: string) => ({ ...reelFromClip(clip)!, id })
    expect(interleave([[r('a'), r('b')], [r('c'), r('a'), r('d')]]).map((x) => x.id)).toEqual(['a', 'c', 'b', 'd'])
  })
  it('embeds the source video with its start and end', () => {
    expect(youtubeClipEmbedUrl('abcdefghijk', 10, 50)).toContain('/embed/abcdefghijk?autoplay=1&rel=0&playsinline=1&start=10&end=50')
  })
})

describe('swipes', () => {
  it('right follows, left skips, up and down move, a nudge does nothing', () => {
    expect([swipeAction(120, 0), swipeAction(-120, 0), swipeAction(0, -120), swipeAction(0, 120), swipeAction(20, 20)]).toEqual(['follow', 'skip', 'next', 'previous', null])
  })
})
