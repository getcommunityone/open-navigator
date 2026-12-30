import { describe, expect, it } from 'vitest'
import { clockTime, quoteWatchUrl, youtubeClipEmbedUrl, youtubeEmbedUrl, youtubeHoverEmbedUrl, youtubeVideoId } from './youtubeEmbed'

describe('youtubeVideoId (#972)', () => {
  it('reads watch, short and embed URLs', () => {
    expect(youtubeVideoId('https://www.youtube.com/watch?v=7VghnjHd_1w&t=7747s')).toBe('7VghnjHd_1w')
    expect(youtubeVideoId('https://youtu.be/7VghnjHd_1w?t=12')).toBe('7VghnjHd_1w')
    expect(youtubeVideoId('https://m.youtube.com/embed/7VghnjHd_1w')).toBe('7VghnjHd_1w')
  })
  it('is null for anything that is not a YouTube recording', () => {
    expect(youtubeVideoId(null)).toBeNull()
    expect(youtubeVideoId('not a url')).toBeNull()
    expect(youtubeVideoId('https://example.gov/agenda.pdf')).toBeNull()
    expect(youtubeVideoId('https://youtube.com.evil.net/watch?v=7VghnjHd_1w')).toBeNull()
    expect(youtubeVideoId('https://www.youtube.com/watch?v=bad')).toBeNull()
  })
})

describe('youtubeEmbedUrl (#972)', () => {
  it('starts at the quoted moment, in whole seconds, on the no-cookie host', () => {
    const u = new URL(youtubeEmbedUrl('7VghnjHd_1w', 7747.466))
    expect(u.origin + u.pathname).toBe('https://www.youtube-nocookie.com/embed/7VghnjHd_1w')
    expect(u.searchParams.get('start')).toBe('7747')
    expect(u.searchParams.get('autoplay')).toBe('1')
  })
  it('starts at the beginning when the passage has no timing', () => {
    expect(new URL(youtubeEmbedUrl('7VghnjHd_1w', null)).searchParams.has('start')).toBe(false)
    expect(new URL(youtubeEmbedUrl('7VghnjHd_1w', -3)).searchParams.has('start')).toBe(false)
  })
})

describe('clockTime', () => {
  it('formats minutes and hours', () => {
    expect(clockTime(247)).toBe('4:07')
    expect(clockTime(7747.4)).toBe('2:09:07')
  })
})

describe('youtubeHoverEmbedUrl (#1277)', () => {
  it('autoplays muted at the quoted second, inline, with controls, on the privacy-enhanced host', () => {
    const u = youtubeHoverEmbedUrl('7VghnjHd_1w', 247.9)
    expect(u).toContain('https://www.youtube-nocookie.com/embed/7VghnjHd_1w?')
    expect(u).toContain('autoplay=1&mute=1&start=247&playsinline=1&controls=1')
  })
  it('leaves out start with no moment', () => {
    expect(youtubeHoverEmbedUrl('7VghnjHd_1w', null)).toContain('autoplay=1&mute=1&playsinline=1&controls=1')
    expect(youtubeHoverEmbedUrl('7VghnjHd_1w', 0)).not.toContain('start=')
  })
})

describe('quoteWatchUrl (#2725)', () => {
  it('plays an Open Publica meeting\'s own YouTube recording at the quote, not its openpublica.com page', () => {
    expect(quoteWatchUrl('https://www.openpublica.com/meetings/m1', 61.9, '7VghnjHd_1w')).toBe('https://www.youtube.com/watch?v=7VghnjHd_1w&t=61s')
    expect(quoteWatchUrl('https://www.openpublica.com/meetings/m1', null, '7VghnjHd_1w')).toBe('https://www.youtube.com/watch?v=7VghnjHd_1w')
  })
  it('keeps the video URL, at the quote for YouTube, and never adds a time to a page that is not a recording', () => {
    expect(quoteWatchUrl('https://www.youtube.com/watch?v=7VghnjHd_1w', 61, null)).toBe('https://www.youtube.com/watch?v=7VghnjHd_1w&t=61s')
    expect(quoteWatchUrl('https://www.openpublica.com/meetings/m1', 61, null)).toBe('https://www.openpublica.com/meetings/m1')
    expect(quoteWatchUrl(null, 61, null)).toBeNull()
  })
})

// #2975: the map card's video takes commands (sound on/off without a reload), and starts with sound when the reader chose it.
describe('youtubeHoverEmbedUrl sound (#2975)', () => {
  it('enables the player API, muted by default and with sound when asked', () => {
    const muted = youtubeHoverEmbedUrl('7VghnjHd_1w', 10)
    expect(muted).toContain('enablejsapi=1')
    expect(muted).toContain('mute=1')
    const loud = youtubeHoverEmbedUrl('7VghnjHd_1w', 10, { sound: true })
    expect(loud).toContain('enablejsapi=1')
    expect(loud).toContain('mute=0')
    expect(loud).not.toContain('mute=1')
  })
})

describe('youtubeClipEmbedUrl (#5591)', () => {
  it('opens a clip with YouTube’s own captions on, between its start and end', () => {
    const q = new URL(youtubeClipEmbedUrl('7VghnjHd_1w', 12.5, 72.5)).searchParams
    expect([q.get('start'), q.get('end'), q.get('cc_load_policy')]).toEqual(['12', '73', '1'])
  })
  it('leaves the other embeds as they are', () => {
    expect(youtubeEmbedUrl('7VghnjHd_1w', 10) + youtubeHoverEmbedUrl('7VghnjHd_1w', 10)).not.toContain('cc_load_policy')
  })
})
