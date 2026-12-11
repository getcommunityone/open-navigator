import { describe, expect, it } from 'vitest'
import { internalMeetingUrl, meetingPageHref, resolvedMeetingPath } from './meetingHref'

describe('meetingPageHref', () => {
  it('opens an analyzed meeting', () => expect(meetingPageHref({ meetingId: 12 })).toBe('/meetings/12'))
  it('carries the quoted second', () => expect(meetingPageHref({ meetingId: 12, startSeconds: 95.7 })).toBe('/meetings/12?t=95'))
  it('opens an Open Publica meeting on its own page', () =>
    expect(meetingPageHref({ videoId: 'openpublica:abc123' })).toBe('/meetings/openpublica/abc123'))
  it('sends a bare recording to the video page, never YouTube', () =>
    expect(meetingPageHref({ videoId: 'dQw4w9WgXcQ', startSeconds: 30 })).toBe('/meetings/video/dQw4w9WgXcQ?t=30'))
  it('uses youtubeId when video_id is not a YouTube id', () =>
    expect(meetingPageHref({ videoId: 'openpublica:x', youtubeId: 'dQw4w9WgXcQ' })).toBe('/meetings/openpublica/x'))
  it('keeps an in-app url', () => expect(meetingPageHref({ url: '/meetings/5?t=9' })).toBe('/meetings/5?t=9'))
  it('reads the id out of a YouTube url', () =>
    expect(meetingPageHref({ url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ' })).toBe('/meetings/video/dQw4w9WgXcQ'))
  it('maps an openpublica.com meeting page to ours', () =>
    expect(meetingPageHref({ url: 'https://www.openpublica.com/meetings/6b0d948c3cc017ace2379359' })).toBe('/meetings/openpublica/6b0d948c3cc017ace2379359'))
  it('sends an Open Publica archive.org recording to the resolver page', () => {
    const u = 'https://archive.org/download/openpublica-fresno-california-784d/784d.mp4'
    expect(meetingPageHref({ url: u })).toBe(`/meetings/recording?u=${encodeURIComponent(u)}`)
  })
  it('leaves other archive.org files alone', () => expect(meetingPageHref({ url: 'https://archive.org/download/other/x.mp4' })).toBeUndefined())
  it('has nothing for a non-YouTube external url', () => expect(meetingPageHref({ url: 'https://example.gov/m' })).toBeUndefined())
})

describe('internalMeetingUrl', () => {
  it('keeps an Open Publica meeting on site', () =>
    expect(internalMeetingUrl('https://www.openpublica.com/meetings/abc')).toBe('/meetings/openpublica/abc'))
  it('keeps the moment of a YouTube link', () =>
    expect(internalMeetingUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=61s')).toBe('/meetings/video/dQw4w9WgXcQ?t=61'))
  it('is undefined for nothing', () => expect(internalMeetingUrl(null)).toBeUndefined())
})

describe('resolvedMeetingPath', () => {
  it('goes to the analyzed meeting at the quoted second', () =>
    expect(resolvedMeetingPath({ event_meeting_id: 79880, openpublica_meeting_id: null }, '95')).toBe('/meetings/79880?t=95'))
  it('prefers the analyzed meeting over Open Publica', () =>
    expect(resolvedMeetingPath({ event_meeting_id: 1, openpublica_meeting_id: 'x' })).toBe('/meetings/1'))
  it('falls back to the Open Publica meeting', () =>
    expect(resolvedMeetingPath({ event_meeting_id: null, openpublica_meeting_id: 'abc' })).toBe('/meetings/openpublica/abc'))
  it('is undefined when we hold neither', () => {
    expect(resolvedMeetingPath({ event_meeting_id: null, openpublica_meeting_id: null })).toBeUndefined()
    expect(resolvedMeetingPath(undefined)).toBeUndefined()
  })
})
