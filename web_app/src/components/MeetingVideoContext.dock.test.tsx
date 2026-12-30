// The recording's popup moves out of the way when the reader scrolls (#5679).
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { DOCK_AFTER, popupPlace, scrolledAway } from '../lib/recordingPopup'

const src = readFileSync(new URL('./MeetingVideoContext.tsx', import.meta.url), 'utf8')

describe('the recording popup (#5679)', () => {
  it('stays large for a nudge and moves for a real scroll, up or down', () => {
    expect(scrolledAway(500, 500 + DOCK_AFTER)).toBe(false)
    expect(scrolledAway(500, 501 + DOCK_AFTER)).toBe(true)
    expect(scrolledAway(500, 499 - DOCK_AFTER)).toBe(true)
  })

  it('is centred when large, and at the bottom left when small, away from the Back button', () => {
    expect(popupPlace(false)).toContain('left-1/2 top-1/2')
    expect(popupPlace(true)).toContain('sm:left-4')
    expect(popupPlace(true)).not.toMatch(/sm:right-\d|top-/)
    // On a phone it is a strip along the bottom edge.
    expect(popupPlace(true)).toContain('inset-x-0 bottom-0')
  })

  it('keeps one player for both sizes, so the video never restarts', () => {
    expect(src.match(/<ReactPlayer$/gm) ?? src.match(/<ReactPlayer\s/g)).toHaveLength(1)
    expect(src).not.toMatch(/docked \?\s*\(?\s*<ReactPlayer/)
  })

  it('has a button to make it large again, and Close resets the size', () => {
    expect(src).toContain('aria-label="Make the video bigger"')
    const close = src.slice(src.indexOf('setOpen(false)'), src.indexOf('aria-label="Close video"'))
    expect(close).toContain('setPlaying(false)')
    expect(close).toContain('setDocked(false)')
  })
})
