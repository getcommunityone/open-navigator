import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { isNarrowScreen, isTouchOnly, prefersStillMedia } from './touchOnly'

describe('isTouchOnly', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('follows the (hover: none) / (pointer: coarse) media query (#1277)', () => {
    vi.stubGlobal('window', { matchMedia: (q: string) => ({ matches: q === '(hover: none), (pointer: coarse)' }) })
    expect(isTouchOnly()).toBe(true)
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    expect(isTouchOnly()).toBe(false)
  })
  it('is false without matchMedia or a window', () => {
    vi.stubGlobal('window', {})
    expect(isTouchOnly()).toBe(false)
    vi.stubGlobal('window', undefined)
    expect(isTouchOnly()).toBe(false)
  })
})

describe('prefersStillMedia (#1277)', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('is true for reduced motion, reduced data or Save-Data', () => {
    vi.stubGlobal('window', { matchMedia: (q: string) => ({ matches: q === '(prefers-reduced-motion: reduce)' }) })
    expect(prefersStillMedia()).toBe(true)
    vi.stubGlobal('window', { matchMedia: (q: string) => ({ matches: q === '(prefers-reduced-data: reduce)' }) })
    expect(prefersStillMedia()).toBe(true)
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    vi.stubGlobal('navigator', { connection: { saveData: true } })
    expect(prefersStillMedia()).toBe(true)
  })
  it('is false otherwise', () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    vi.stubGlobal('navigator', {})
    expect(prefersStillMedia()).toBe(false)
  })
})

describe('isNarrowScreen (#4566)', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('follows (max-width: 640px), whatever the pointer', () => {
    vi.stubGlobal('window', { matchMedia: (q: string) => ({ matches: q === '(max-width: 640px)' }) })
    expect(isNarrowScreen()).toBe(true)
    expect(isTouchOnly()).toBe(false)
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    expect(isNarrowScreen()).toBe(false)
    vi.stubGlobal('window', {})
    expect(isNarrowScreen()).toBe(false)
  })
  it('the story maps say "Tap or click" on a narrow screen with a hover pointer, never "Hover" alone', () => {
    const src = (f: string) => readFileSync(join(__dirname, '..', 'components', 'stance', f), 'utf8')
    const county = src('StoryCountyMap.tsx')
    expect(county).toContain('const narrow = !touch && isNarrowScreen()')
    expect(county).toContain("narrow ? 'Tap or click a county to open its story.'")
    expect(county).toContain("'Tap or click a county to see its count.'")
    const states = src('StoryDotMap.tsx')
    expect(states).toContain('const narrow = !touch && isNarrowScreen()')
    expect(states).toContain("'Tap or click a state to open its story.'")
  })
})
