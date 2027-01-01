// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { ReelClip } from '../api/reels'
import { youtubeClipEmbedUrl } from '../lib/youtubeEmbed'
import { MAX_CLIP_SECONDS, emptyReelsText, followStep, formatViralViews, interleave, landingAt, myReelSources, nextMeetingAt, nextOffset, previousMeetingAt, playOrder, positionLabel, reelFromClip, reelsTabLabel, shownReels, swipeAction, topicSaid, viralBadgeLabel, voteTally, withPicked } from './reels'

const clip: ReelClip = {
  reel_id: 'd1', kind: 'decision', event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10.7, end_seconds: 70.7,
  headline: 'Council approves a test item', outcome: 'Approved', vote_yes: 4, vote_no: 0, jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
  theme: 'Zoning and Land Use', summary: 'The council approved a test item.',
}

describe('a served clip as a reel', () => {
  it('maps the record, in whole seconds, with links to the meeting and the decision', () => {
    expect(reelFromClip(clip)).toEqual({
      id: 'd1', kind: 'decision', topics: [], topicMentions: null, matchedPhrases: [], meetingId: 5, videoId: 'abcdefghijk', player: 'youtube', mediaUrl: null, start: 10, end: 70, headline: 'Council approves a test item', outcome: 'Approved',
      voteYes: 4, voteNo: 0, jurisdictionId: 'testville_1', stateCode: 'AL', townName: 'Testville', place: 'Testville, AL',
      bodyName: 'City Council', date: '2026-01-02', theme: 'Zoning and Land Use', summary: 'The council approved a test item.',
      viralCategory: null, viralViewCount: null, viralSourceUrl: null, viralCheckedDate: null, meetingUrl: '/meetings/5?t=10', decisionUrl: '/decisions/d1',
    })
    expect(reelFromClip(clip)!.end - reelFromClip(clip)!.start).toBe(MAX_CLIP_SECONDS)
  })
  it('takes a topic clip for what it is: no decision, no vote, and our own page for the recording with no meeting page (#5698)', () => {
    const topics = [{ slug: 'data-center', name: 'Data center' }]
    const served: ReelClip = { ...clip, reel_id: 'topic-1', kind: 'topic', event_decision_id: null, event_meeting_id: null, headline: 'Data center', topics, topic_mentions: 6, matched_phrases: ['data center'] }
    expect(reelFromClip(served)).toMatchObject({
      id: 'topic-1', kind: 'topic', meetingId: null, meetingUrl: '/meetings/video/abcdefghijk?t=10', decisionUrl: null,
      outcome: null, voteYes: null, voteNo: null, theme: null, summary: null, topics, topicMentions: 6, matchedPhrases: ['data center'],
    })
    expect(reelFromClip({ ...served, event_meeting_id: 5 })!.meetingUrl).toBe('/meetings/5?t=10')
  })
  it('says how often a topic is said from the record’s own count, and nothing without one', () => {
    const said = (topicMentions: number | null, ...matchedPhrases: string[]) => topicSaid({ topicMentions, matchedPhrases })
    expect(said(1, 'shelter')).toBe('“shelter” said 1 time in this clip')
    expect(said(1200, 'shelter')).toBe('“shelter” said 1,200 times in this clip')
    expect(said(4, 'shelter', 'warming center')).toBe('The topic comes up 4 times in this clip, including “shelter”')
    expect(said(4)).toBe('The topic comes up 4 times in this clip')
    expect([said(null, 'shelter'), said(0)]).toEqual([null, null])
  })
  it('keeps what the record lacks as null', () => {
    const bare = { ...clip, outcome: null, vote_yes: null, vote_no: null, jurisdiction_id: null, jurisdiction_name: null, state_code: null, body_name: null, meeting_date: null, theme: null, summary: undefined }
    expect(reelFromClip(bare)).toMatchObject({ theme: null, summary: null, outcome: null, voteYes: null, voteNo: null, jurisdictionId: null, townName: null, place: '', bodyName: null, date: null })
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
    expect(reelFromClip({ ...clip, video_id: 'openpublica:1', player: 'file', media_url: null })).toBeNull()
    expect(reelFromClip({ ...clip, video_id: 'openpublica:1', player: 'file', media_url: 'javascript:alert(1)' })).toBeNull()
  })
  it('accepts an Open Publica file clip with a safe http(s) media_url and opens its meeting page (#5702)', () => {
    const fileClip: ReelClip = {
      ...clip,
      reel_id: 'topic-op1',
      kind: 'topic',
      event_decision_id: null,
      event_meeting_id: null,
      video_id: 'openpublica:abc123',
      player: 'file',
      media_url: 'https://archive.org/download/test-item/video.mp4',
      headline: 'Housing',
      topics: [{ slug: 'housing', name: 'Housing' }],
      topic_mentions: 5,
      matched_phrases: ['housing'],
    }
    expect(reelFromClip(fileClip)).toMatchObject({
      id: 'topic-op1',
      player: 'file',
      mediaUrl: 'https://archive.org/download/test-item/video.mp4',
      meetingUrl: '/meetings/openpublica/abc123',
      decisionUrl: null,
    })
  })
  it('opens our own page for a recording on a city’s meeting portal (#5988)', () => {
    const portal: ReelClip = {
      ...clip, kind: 'topic', event_decision_id: null, event_meeting_id: null, video_id: 'civicclerk:town.portal:12',
      player: 'file', media_url: 'https://media.example.gov/town/12.mp4', platform_meeting_id: 'abc123', start_seconds: 90, end_seconds: 150,
    }
    expect(reelFromClip(portal)).toMatchObject({ player: 'file', meetingUrl: '/meetings/platform/abc123?t=90' })
    expect(reelFromClip({ ...portal, platform_meeting_id: null })).toBeNull()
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

describe('a moment chosen in the Topic map (#5525)', () => {
  const r = (id: string) => ({ ...reelFromClip(clip)!, id })
  const ids = (picks: [string, string][]) => withPicked([r('a'), r('b'), r('c')], picks.map(([id, after]) => ({ reel: r(id), after }))).map((x) => x.id)
  it('plays right after the clip the reader was on, once, and Prev goes back to that clip', () => {
    expect(ids([['new', 'a']])).toEqual(['a', 'new', 'b', 'c'])
    expect(ids([['c', 'a']])).toEqual(['a', 'c', 'b'])
    expect(ids([['a', 'b']])).toEqual(['b', 'a', 'c'])
  })
  it('follows on from another chosen moment, there and back', () => {
    expect(ids([['x', 'a'], ['y', 'x']])).toEqual(['a', 'x', 'y', 'b', 'c'])
    expect(ids([['x', 'a'], ['y', 'x'], ['x', 'y']])).toEqual(['a', 'y', 'x', 'b', 'c'])
  })
  it('changes nothing for the clip they are on, and keeps a moment whose clip is gone', () => {
    expect(ids([['a', 'a']])).toEqual(['a', 'b', 'c'])
    expect(ids([['new', 'gone']])).toEqual(['a', 'b', 'c', 'new'])
  })
})

describe('the order the clips play in (#5525)', () => {
  const r = (id: string) => ({ ...reelFromClip(clip)!, id })
  const order = (picks: [string, string][], skipped: string[] = [], linked: string | null = null) =>
    playOrder(['a', 'b', 'x', 'c'].map(r), picks.map(([id, after]) => ({ reel: r(id), after })), skipped, linked).map((c) => c.id)
  it('puts a moment chosen from a linked clip right after that clip, so Prev returns to it', () => {
    expect(order([], [], 'x')).toEqual(['x', 'a', 'b', 'c'])
    expect(order([['y', 'x']], [], 'x')).toEqual(['x', 'y', 'a', 'b', 'c'])
  })
  it('keeps a chosen moment in its place when the clip before it is skipped', () => {
    expect(order([['y', 'a']], ['a'])).toEqual(['y', 'b', 'x', 'c'])
    expect(order([['y', 'a']], ['y'])).toEqual(['a', 'b', 'x', 'c'])
  })
  it('shows a linked clip even when it was skipped earlier', () => {
    expect(order([], ['x'], 'x')).toEqual(['x', 'a', 'b', 'c'])
  })
})

describe('the feed’s next page', () => {
  it('asks for the next 12 until the total is reached', () => {
    expect(nextOffset({ offset: 0, limit: 12, total: 30 })).toBe(12)
    expect(nextOffset({ offset: 12, limit: 12, total: 30 })).toBe(24)
  })
  it('asks nothing after a short last page, a full last page, or an empty feed', () => {
    expect(nextOffset({ offset: 24, limit: 12, total: 30 })).toBeUndefined()
    expect(nextOffset({ offset: 12, limit: 12, total: 24 })).toBeUndefined()
    expect(nextOffset({ offset: 0, limit: 12, total: 0 })).toBeUndefined()
  })
})

describe('what the check does', () => {
  const town = { jurisdictionId: 'testville_1', townName: 'Testville' }
  it('follows the clip’s town for a signed-in reader', () => {
    expect(followStep(town, true, new Set(['other_2']))).toEqual({ kind: 'follow', placeId: 'testville_1', townName: 'Testville' })
  })
  it('asks a signed-out reader to sign in, naming the town', () => {
    expect(followStep(town, false, new Set())).toEqual({ kind: 'prompt', placeId: 'testville_1', townName: 'Testville' })
  })
  it('only moves on when the town is already followed or the record names none', () => {
    expect(followStep(town, true, new Set(['testville_1']))).toEqual({ kind: 'next' })
    for (const signedIn of [true, false]) {
      expect(followStep({ ...town, jurisdictionId: null }, signedIn, new Set())).toEqual({ kind: 'next' })
      expect(followStep({ ...town, townName: null }, signedIn, new Set())).toEqual({ kind: 'next' })
    }
  })
})

describe('why there is no clip', () => {
  const none = { followingTab: false, followsFailed: false, sources: 0, loaded: 0, failed: false }
  it('says a load failed before saying every clip was skipped', () => {
    expect(emptyReelsText({ ...none, loaded: 12, failed: true })).toBe('Clips could not be loaded right now.')
    expect(emptyReelsText({ ...none, loaded: 12 })).toBe('You skipped every clip here.')
  })
  it('says the rest only when true', () => {
    expect(emptyReelsText(none)).toBe('No clips to show yet.')
    expect(emptyReelsText({ ...none, failed: true })).toBe('Clips could not be loaded right now.')
    expect(emptyReelsText({ ...none, followingTab: true })).toBe('Choose your town, or follow one, to fill this tab.')
    expect(emptyReelsText({ ...none, followingTab: true, followsFailed: true })).toBe('Clips could not be loaded right now.')
    expect(emptyReelsText({ ...none, followingTab: true, sources: 1 })).toBe('No clips yet from your towns and topics.')
  })
})

describe('playing on past the first minute (#5900)', () => {
  const served = (discussion_end_seconds?: number | null) => reelFromClip({ ...clip, discussion_end_seconds } as ReelClip)!.end
  it('plays to where the discussion ends when the list says, and never stops before the clip does', () => {
    expect([served(400.9), served(null), served(undefined), served(12)]).toEqual([400, 70, 70, 70])
  })
})

describe('the next meeting in a list, and the one before', () => {
  const list = ([['a', 1], ['b', 1], ['c', 2], ['d', 1], ['e', null], ['f', 3]] as const).map(([id, meetingId]) => ({ id, meetingId }))
  it('skips the rest of this meeting and any already met, and counts a clip with no meeting as its own', () => {
    expect([nextMeetingAt(list, 0), nextMeetingAt(list, 2), nextMeetingAt(list, 4), nextMeetingAt(list, 5)]).toEqual([2, 4, 5, -1])
    expect([previousMeetingAt(list, 3), previousMeetingAt(list, 1), previousMeetingAt(list, 6)]).toEqual([2, -1, 5])
  })
})

describe('landing back in a meeting (#5900)', () => {
  const list = ([['a1', 1], ['x1', 2], ['a2', 1], ['x2', 2]] as const).map(([id, meetingId]) => ({ id, meetingId }))
  it('is on the clip left there, when that is the way being gone', () => {
    expect(landingAt(list, 2, 1, { 2: 'x1' })).toBe(1)
    expect(landingAt(list, 0, 1, { 2: 'x2' })).toBe(3)
  })
  it('is never the other way, which would go round in a circle', () => {
    expect(landingAt(list, 1, 0, { 1: 'a2' })).toBe(0)
    expect(landingAt(list, 1, -1, { 1: 'a2' })).toBe(-1)
  })
})

describe('swipes', () => {
  it('goes sideways through a meeting, up and down between meetings, and a nudge does nothing', () => {
    expect([swipeAction(-120, 0), swipeAction(120, 0), swipeAction(0, -120), swipeAction(0, 120), swipeAction(20, 20)]).toEqual(['next', 'previous', 'nextMeeting', 'previousMeeting', null])
  })
})

describe('the clips Reels plays', () => {
  const list = ['a', 'b', 'c'].map((id) => ({ ...reelFromClip(clip)!, id }))
  const ids = (skipped: string[], linked: string | null) => shownReels(list, skipped, linked).map((r) => r.id)

  it('leaves out the skipped ones and keeps the order', () => {
    expect(ids([], null)).toEqual(['a', 'b', 'c'])
    expect(ids(['b'], null)).toEqual(['a', 'c'])
  })
  it('puts a clip opened by its link first', () => {
    expect(ids([], 'c')).toEqual(['c', 'a', 'b'])
  })
  it('plays a linked clip even if it was skipped earlier, and still leaves out the other skipped ones (#5487)', () => {
    expect(ids(['c', 'a'], 'c')).toEqual(['c', 'b'])
  })
  it('changes nothing for a link to a clip that is not loaded', () => {
    expect(ids(['b'], 'zzz')).toEqual(['a', 'c'])
  })
})

describe('the clip’s number (#5520)', () => {
  it('counts from one, with the total', () => {
    expect(positionLabel(1, 2325)).toBe('1 of 2,325')
    expect(positionLabel(2325, 2325)).toBe('2,325 of 2,325')
  })
  it('is left out when the total isn’t known or doesn’t fit', () => {
    expect(positionLabel(1, null)).toBeNull()
    expect(positionLabel(0, 5)).toBeNull()
    expect(positionLabel(6, 5)).toBeNull()
  })
})

describe('the reader’s own tab (#5520)', () => {
  it('is My town, My towns with two or more, My topics with topics alone', () => {
    expect(reelsTabLabel(0, 0)).toBe('My town')
    expect(reelsTabLabel(1, 3)).toBe('My town')
    expect(reelsTabLabel(2, 0)).toBe('My towns')
    expect(reelsTabLabel(0, 1)).toBe('My topics')
  })
  it('starts with their own towns, then what they follow, each once, and only places and topics', () => {
    const follows = [
      { target_type: 'place', target_id: 'b_1' }, { target_type: 'official', target_id: 'x' },
      { target_type: 'place', target_id: 'a_1' }, { target_type: 'topic', target_id: 'a_1' },
    ]
    expect(myReelSources(['a_1', 'c_1'], follows)).toEqual([
      { target_type: 'place', target_id: 'a_1' }, { target_type: 'place', target_id: 'c_1' }, { target_type: 'place', target_id: 'b_1' }, { target_type: 'topic', target_id: 'a_1' },
    ])
    expect(myReelSources([], [])).toEqual([])
  })
})

describe('viral view formatting (#6008)', () => {
  it('floors verified counts into compact view labels and drops missing or small counts', () => {
    expect(formatViralViews(null)).toBeNull()
    expect(formatViralViews(undefined)).toBeNull()
    expect(formatViralViews(0)).toBeNull()
    expect(formatViralViews(999)).toBeNull()
    expect(formatViralViews(1083)).toBe('1K+ views')
    expect(formatViralViews(100000)).toBe('100K+ views')
    expect(formatViralViews(366643)).toBe('366K+ views')
    expect(formatViralViews(402000)).toBe('402K+ views')
    expect(formatViralViews(1000000)).toBe('1M+ views')
    expect(formatViralViews(1300000)).toBe('1.3M+ views')
    expect(formatViralViews(2600105)).toBe('2.6M+ views')
  })
  it('builds the badge label with views or falls back to Viral', () => {
    expect(viralBadgeLabel(null)).toBe('Viral')
    expect(viralBadgeLabel(999)).toBe('Viral')
    expect(viralBadgeLabel(1083)).toBe('Viral · 1K+ views')
    expect(viralBadgeLabel(100000)).toBe('Viral · 100K+ views')
    expect(viralBadgeLabel(1300000)).toBe('Viral · 1.3M+ views')
  })
})
