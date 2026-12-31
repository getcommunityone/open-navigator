// The recording's popup moves out of the way when the reader scrolls (#5679).
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { DOCK_AFTER, isOnScreen, popupPlace, scrolledAway } from '../lib/recordingPopup'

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
    expect(src.match(/<RecordingPlayer$/gm) ?? src.match(/<RecordingPlayer\s/g)).toHaveLength(1)
    expect(src).not.toMatch(/docked \?\s*\(?\s*<RecordingPlayer/)
  })

  it('has a button to make it large again, and Close resets the size', () => {
    expect(src).toContain('aria-label="Make the video bigger"')
    const close = src.slice(src.indexOf('const close ='), src.indexOf('const playInPage ='))
    expect(close).toContain('setPlaying(false)')
    expect(close).toContain('setDocked(false)')
    expect(src.slice(src.indexOf('Make the video bigger'))).toContain('onClick={close}')
  })
})

describe("a page with its own video (#5679)", () => {
  it('counts the video as on screen when at least half of it shows', () => {
    expect(isOnScreen({ top: 100, bottom: 400 }, 800)).toBe(true)
    expect(isOnScreen({ top: -150, bottom: 150 }, 800)).toBe(true)
    expect(isOnScreen({ top: -151, bottom: 149 }, 800)).toBe(false)
    expect(isOnScreen({ top: 700, bottom: 1000 }, 800)).toBe(false)
    expect(isOnScreen({ top: 0, bottom: 0 }, 800)).toBe(false) // hidden
    expect(isOnScreen(undefined, 800)).toBe(false)
  })

  it('plays there first and opens the popup only when it can not', () => {
    expect(src).toContain('if (!playInPage(item, true)) play(item)')
    expect(src).toContain('if (!playInPage(moment, false)) play(moment)')
    // The popup closes before the page's player starts, so two copies never play at once.
    const inPage = src.slice(src.indexOf('const playInPage ='), src.indexOf('const playClip ='))
    expect(inPage.indexOf('close()')).toBeLessThan(inPage.indexOf('player.play('))
  })

  it('is handed over by the page player, and taken back when it leaves the page', () => {
    const player = readFileSync(new URL('./MeetingPlayer.tsx', import.meta.url), 'utf8')
    expect(player).toContain('return () => setPagePlayer(null)')
  })
})
