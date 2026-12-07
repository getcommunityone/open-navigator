import { afterEach, describe, expect, it, vi } from 'vitest'
import { isIOS, isInstalled } from './installPrompt'

describe('install prompt helpers (#2367)', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('isInstalled is false, not a crash, where there is a window but no navigator (server render, tests)', () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    vi.stubGlobal('navigator', undefined)
    expect(isInstalled()).toBe(false)
  })

  it('isInstalled reads standalone display mode', () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: true }) })
    expect(isInstalled()).toBe(true)
  })

  it('isIOS knows an iPhone from an Android phone', () => {
    expect(isIOS('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)')).toBe(true)
    expect(isIOS('Mozilla/5.0 (Linux; Android 15)')).toBe(false)
  })
})
