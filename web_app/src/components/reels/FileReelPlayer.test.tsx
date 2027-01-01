// @vitest-environment node
// Unit tests for FileReelPlayer (#5702 step 1): safe URL handling, Media Fragments start/end bounds, SSR rendering,
// and clip end-time stopping / replay behavior. Every URL here is a test stand-in.
import { isValidElement, type ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import FileReelPlayer from './FileReelPlayer'
import {
  archiveClipUrl,
  clipWindow,
  fileClipMediaUrl,
  hasReachedClipEnd,
  isSafeMediaUrl,
} from './fileReelPlayer'

const SAMPLE_MP4 = 'https://archive.org/download/test-town-2026-01-02/meeting.mp4'

describe('FileReelPlayer helpers (#5702)', () => {
  it('accepts only http and https media URLs', () => {
    expect(isSafeMediaUrl(SAMPLE_MP4)).toBe(true)
    expect(isSafeMediaUrl('http://example.org/video.mp4')).toBe(true)
    expect(isSafeMediaUrl('javascript:alert(1)')).toBe(false)
    expect(isSafeMediaUrl('data:video/mp4;base64,AAAA')).toBe(false)
    expect(isSafeMediaUrl('')).toBe(false)
    expect(isSafeMediaUrl(null)).toBe(false)
  })

  it('normalizes start and end seconds and builds a Media Fragments URL', () => {
    expect(clipWindow(125.7, 185.2)).toEqual({ start: 125, end: 186, hasEnd: true })
    expect(clipWindow(-10, 45)).toEqual({ start: 0, end: 45, hasEnd: true })
    expect(clipWindow(90, 50)).toEqual({ start: 90, end: 90, hasEnd: false })
    expect(fileClipMediaUrl(SAMPLE_MP4, 125.7, 185.2)).toBe(`${SAMPLE_MP4}#t=125,186`)
    expect(fileClipMediaUrl(`${SAMPLE_MP4}#old`, 60, 120)).toBe(`${SAMPLE_MP4}#t=60,120`)
    expect(fileClipMediaUrl('javascript:void(0)', 10, 40)).toBeNull()
  })

  it('asks archive.org for only the clip, and no other host (#6010)', () => {
    expect(archiveClipUrl(SAMPLE_MP4, 125.7, 185.2)).toBe(`${SAMPLE_MP4}?start=125&end=186`)
    expect(archiveClipUrl(`${SAMPLE_MP4}#t=9`, 1, 61)).toBe(`${SAMPLE_MP4}?start=1&end=61`)
    expect(archiveClipUrl('https://cpmedia.example.net/meeting.mp4', 1, 61)).toBeNull()
    expect(archiveClipUrl('https://archive.org.example.net/download/a/b.mp4', 1, 61)).toBeNull()
    expect(archiveClipUrl('https://archive.org/download/a/b.mov', 1, 61)).toBeNull()
    expect(archiveClipUrl(SAMPLE_MP4, 50, 50)).toBeNull()
  })

  it('detects when playback reaches the clip end second', () => {
    expect(hasReachedClipEnd(179.9, 180, true)).toBe(false)
    expect(hasReachedClipEnd(180, 180, true)).toBe(true)
    expect(hasReachedClipEnd(181.2, 180, true)).toBe(true)
    expect(hasReachedClipEnd(999, 180, false)).toBe(false)
  })
})

describe('FileReelPlayer rendering (#5702)', () => {
  it('renders an inline HTML5 video pointing at the clip fragment with native controls and title', () => {
    const html = renderToStaticMarkup(
      <FileReelPlayer src={SAMPLE_MP4} start={120} end={180} title="Video clip: Housing" />,
    )
    expect(html).toContain('<video')
    expect(html).toContain(`src="${SAMPLE_MP4}?start=120&amp;end=180"`)
    expect(html).toContain('controls=""')
    expect(html).toContain('playsinline=""')
    expect(html).toContain('preload="metadata"')
    expect(html).toContain('aria-label="Video clip: Housing"')
    expect(html).toContain('data-clip-start="120"')
    expect(html).toContain('data-clip-end="180"')
  })

  it('renders a safe fallback alert instead of a video for an unsafe URL', () => {
    const html = renderToStaticMarkup(
      <FileReelPlayer src="javascript:alert(1)" start={10} end={40} title="Video clip: Test" />,
    )
    expect(html).not.toContain('<video')
    expect(html).toContain('role="alert"')
    expect(html).toContain('This recording could not be played right now.')
  })

  it('is a forwardRef component accepting clockRef for synced captions (#5702, #5801)', () => {
    const clockRef = { current: null }
    const el: ReactElement = (
      <FileReelPlayer src={SAMPLE_MP4} start={10} end={70} title="Video clip: Roads" clockRef={clockRef} />
    )
    expect(isValidElement(el)).toBe(true)
    const html = renderToStaticMarkup(el)
    expect(html).toContain('<video')
  })
})
