import { renderToStaticMarkup } from 'react-dom/server'
import { createRef } from 'react'
import { describe, expect, it } from 'vitest'
import MapQuoteControls, { MeetingButtons, POPUP_GAP, POPUP_MARGIN, cardPosition, visibleRoom } from './MapQuoteControls'
import { meetingPopupLinks } from './meetingPopupLinks'
import { meetingRedirectPath } from '../../pages/MeetingByVideo'

// #3399: the hovered meeting as an overlay popup beside the pointer, with Summary, Transcript and Watch video.
describe('meetingPopupLinks', () => {
  it('opens the meeting page at its summary, its transcript and the quote moment', () => {
    expect(meetingPopupLinks({ videoId: 'g6umyGE8XoI', startSeconds: 5918 })).toEqual({
      summary: '/meetings/video/g6umyGE8XoI#summary',
      transcript: '/meetings/video/g6umyGE8XoI#transcript',
      watch: '/meetings/video/g6umyGE8XoI?t=5918',
    })
  })

  it('uses the analysed meeting page when the record gives one', () => {
    expect(meetingPopupLinks({ url: '/meetings/4014', videoId: 'g6umyGE8XoI', startSeconds: 60 })).toEqual({
      summary: '/meetings/4014#summary',
      transcript: '/meetings/4014#transcript',
      watch: '/meetings/4014',
    })
    expect(meetingPopupLinks({ meetingId: 4014, startSeconds: 60 }).watch).toBe('/meetings/4014?t=60')
  })

  it('gives no links, never a broken one, without a meeting or a recording', () => {
    expect(meetingPopupLinks({ url: 'https://example.org/agenda.pdf' })).toEqual({ summary: null, transcript: null, watch: null })
    expect(meetingPopupLinks({})).toEqual({ summary: null, transcript: null, watch: null })
  })
})

describe('MeetingButtons', () => {
  it('shows three labelled links', () => {
    const html = renderToStaticMarkup(<MeetingButtons links={{ summary: '/meetings/1#summary', transcript: '/meetings/1#transcript', watch: '/meetings/1?t=9' }} />)
    expect(html).toContain('href="/meetings/1#summary"')
    expect(html).toContain('href="/meetings/1#transcript"')
    expect(html).toContain('href="/meetings/1?t=9"')
    expect(html).toContain('Summary')
    expect(html).toContain('Transcript')
    expect(html).toContain('Watch video')
    expect(html).not.toContain('disabled')
  })

  it('disables a button with no page and says why in plain words', () => {
    const html = renderToStaticMarkup(<MeetingButtons links={{ summary: null, transcript: null, watch: null }} />)
    expect(html.match(/disabled=""/g)).toHaveLength(3)
    expect(html).not.toContain('href=')
    expect(html).toContain('not available')
  })
})

describe('MapQuoteControls as the meeting popup', () => {
  const links = { summary: '/meetings/video/abc#summary', transcript: '/meetings/video/abc#transcript', watch: '/meetings/video/abc?t=5' }
  const render = (sheet = false) =>
    renderToStaticMarkup(
      <MapQuoteControls wrapRef={createRef<HTMLDivElement>()} anchor={{ x: 10, y: 10 }} step={0} total={3} onStep={() => {}} sound={false} onSound={() => {}} showSound={false} placeName="Jefferson County" onHold={() => {}} sheet={sheet} meeting={{ card: <blockquote>We don&apos;t need data centers</blockquote>, links }} />,
    )

  it('holds the card, Previous / Next with the count, the close button and the three buttons', () => {
    const html = render()
    expect(html).toContain('data-map-meeting-popup')
    expect(html).toContain('We don&#x27;t need data centers')
    expect(html).toContain('1 of 3 quotes')
    expect(html).toContain('data-map-quote-close')
    expect(html).toContain('data-meeting-btn="summary"')
    expect(html).toContain('data-meeting-btn="transcript"')
    expect(html).toContain('data-meeting-btn="watch"')
  })

  it('is a bottom sheet on a phone, with the same buttons', () => {
    const html = render(true)
    expect(html).toContain('map-quote-sheet')
    expect(html).toContain('data-meeting-btn="watch"')
  })
})

describe('popup placement', () => {
  const card = { width: 340, height: 420 }
  const inside = (p: { left: number; top: number }, room: ReturnType<typeof visibleRoom>) => {
    expect(p.left).toBeGreaterThanOrEqual(room.minX)
    expect(p.top).toBeGreaterThanOrEqual(room.minY)
    expect(p.left + card.width).toBeLessThanOrEqual(room.maxX)
    expect(p.top + card.height).toBeLessThanOrEqual(room.maxY)
  }
  const sizes = [
    { width: 1366, height: 768 },
    { width: 1500, height: 950 },
    { width: 1920, height: 1080 },
  ]

  it('stays fully on screen wherever the pointer is, at the three laptop and desktop sizes', () => {
    for (const vp of sizes) {
      const room = visibleRoom(vp)
      for (const x of [20, 300, vp.width / 2, vp.width - 30]) {
        for (const y of [10, 200, 400, 640, vp.height - 5]) {
          const p = cardPosition({ x, y }, { width: room.maxX, height: room.maxY }, card, { gap: POPUP_GAP, minX: room.minX, minY: room.minY })
          inside(p, room)
        }
      }
    }
  })

  it('flips left of the pointer near the right edge, and keeps the pointer clear', () => {
    const room = visibleRoom({ width: 1000, height: 768 })
    const p = cardPosition({ x: 900, y: 100 }, { width: room.maxX, height: room.maxY }, card, { gap: POPUP_GAP, minX: room.minX, minY: room.minY })
    expect(p.flipX).toBe(true)
    expect(p.left + card.width).toBeLessThanOrEqual(900 - POPUP_GAP)
  })

  it('gives the room as the screen less a margin', () => {
    expect(visibleRoom({ width: 1366, height: 768 })).toEqual({ minX: POPUP_MARGIN, minY: POPUP_MARGIN, maxX: 1366 - POPUP_MARGIN, maxY: 768 - POPUP_MARGIN })
  })
})

describe('meetingRedirectPath keeps the anchor', () => {
  it('carries #summary and #transcript to the meeting page', () => {
    expect(meetingRedirectPath({ video_id: 'abc', event_meeting_id: 7 }, '', undefined, '#summary')).toBe('/meetings/7#summary')
    expect(meetingRedirectPath({ video_id: 'abc', event_meeting_id: 7 }, '?t=9', undefined, '#transcript')).toBe('/meetings/7?t=9#transcript')
  })
})
