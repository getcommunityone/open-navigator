import { describe, expect, it } from 'vitest'
import { internalMeetingUrl, meetingPageHref } from './meetingHref'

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
  it('has nothing for a non-YouTube external url', () => expect(meetingPageHref({ url: 'https://example.gov/m' })).toBeUndefined())
})

describe('internalMeetingUrl', () => {
  it('keeps the moment of a YouTube link', () =>
    expect(internalMeetingUrl('https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=61s')).toBe('/meetings/video/dQw4w9WgXcQ?t=61'))
  it('is undefined for nothing', () => expect(internalMeetingUrl(null)).toBeUndefined())
})
