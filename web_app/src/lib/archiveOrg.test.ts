// #5700: a recording on archive.org opens and plays on our own meeting page.
import { describe, expect, it } from 'vitest'
import { archiveEmbedAt, archiveIdentifier, archivePageAt, archiveVideoId, isRecordingId, playableFile } from './archiveOrg'
import { internalMeetingUrl, meetingPageHref, readMeetingHref } from './meetingHref'
import { quoteWatchUrl } from './youtubeEmbed'
import { youtubeThumbnailCandidates } from './youtubeThumbnail'
import { meetingRedirectPath } from '../pages/MeetingByVideo'

const ID = 'extv-City_Council_10-27-26_3_p.m.'

describe('archive.org recordings (#5700)', () => {
  it('knows its own ids from YouTube ones and from anything else', () => {
    expect(archiveIdentifier(`ia:${ID}`)).toBe(ID)
    expect(archiveIdentifier('abcdefghijk')).toBeNull()
    expect(isRecordingId('abcdefghijk')).toBe(true)
    for (const bad of ['ia:', 'ia:../x', 'ia:a/b', 'ia:a?b', 'openpublica:abcdef', null]) expect(isRecordingId(bad)).toBe(false)
  })

  it('opens on our page, at the moment asked for', () => {
    const page = `/meetings/video/${encodeURIComponent(`ia:${ID}`)}`
    expect(meetingPageHref({ videoId: `ia:${ID}`, startSeconds: 61.9 })).toBe(`${page}?t=61`)
    expect(readMeetingHref(`ia:${ID}`)).toBe(page)
    expect(internalMeetingUrl(`https://archive.org/details/${ID}?start=61`)).toBe(`${page}?t=61`)
    expect(archiveVideoId('https://archive.org/search?query=x')).toBeNull()
    expect(meetingRedirectPath({ video_id: `ia:${ID}` }, '?t=61', 'openpublic1')).toBe(`${page}?t=61`)
    expect(meetingRedirectPath({ video_id: `ia:${ID}` }, '', `ia:${ID}`)).toBeNull()
  })

  it('links to the same moment on archive.org', () => {
    expect(archivePageAt(ID, 61.9)).toBe(`https://archive.org/details/${ID}?start=61`)
    expect(archiveEmbedAt(ID, 0)).toBe(`https://archive.org/embed/${ID}`)
    expect(quoteWatchUrl(`https://archive.org/details/${ID}`, 61)).toBe(`https://archive.org/details/${ID}?start=61`)
  })

  it('plays the smaller copy made for browsers, never a private file', () => {
    const own = { name: 'Council.MP4', source: 'original' }
    expect(playableFile('x', [own, { name: 'a b/Council #1.mp4', source: 'derivative' }])).toBe('https://archive.org/download/x/a%20b/Council%20%231.mp4')
    expect(playableFile('x', [own])).toBe('https://archive.org/download/x/Council.MP4')
    expect(playableFile('x', [{ ...own, private: 'true' }, { name: 'x.mp3' }])).toBeNull()
    expect(playableFile('x', undefined)).toBeNull()
  })

  it('has archive.org’s own still', () => {
    expect(youtubeThumbnailCandidates(`ia:${ID}`)).toEqual([`https://archive.org/services/img/${ID}`])
  })
})
