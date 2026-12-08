import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { FINGER_TAP_MS, fingerPressRecent, isFingerPointer } from './touchOnly'

// #1252: on a touch-screen laptop or an iPad with a trackpad, `(hover: hover)` is true, so `isTouchOnly()` is false, yet a
// finger tap still fires an emulated mouseenter before its click. The story maps read the press itself: a finger tap shows
// no hover card and pins no card (the phone rule, #1277); a mouse on the same device keeps hover cards.

describe('finger presses (#1252)', () => {
  it('a finger or a pen is a finger; a mouse or an unknown pointer is not', () => {
    expect(isFingerPointer('touch')).toBe(true)
    expect(isFingerPointer('pen')).toBe(true)
    expect(isFingerPointer('mouse')).toBe(false)
    expect(isFingerPointer('')).toBe(false)
    expect(isFingerPointer(undefined)).toBe(false)
  })

  it("a finger press counts for the tap's emulated hover and click, then expires", () => {
    expect(fingerPressRecent(1000, 1000)).toBe(true)
    expect(fingerPressRecent(1000, 1000 + FINGER_TAP_MS - 1)).toBe(true)
    expect(fingerPressRecent(1000, 1000 + FINGER_TAP_MS)).toBe(false)
    expect(fingerPressRecent(null, 1000)).toBe(false)
    expect(fingerPressRecent(2000, 1000)).toBe(false)
  })
})

describe('the story maps read the press, not (hover) (#1252)', () => {
  const states = readFileSync(new URL('../components/home/StoryStatesMap.tsx', import.meta.url), 'utf8')
  const county = readFileSync(new URL('../components/stance/StoryCountyMap.tsx', import.meta.url), 'utf8')

  it('both maps record the pointer type of each press on their wrapper', () => {
    for (const src of [states, county]) {
      expect(src).toMatch(/const finger = useFingerPress\(\)/)
      expect(src).toMatch(/onPointerDownCapture=\{finger\.onPointerDownCapture\}/)
    }
  })

  it('a finger tap never opens the states map hover card', () => {
    const enter = states.match(/boxActs\.current = \{\n {4}enter: \(i\) => \{\n {6}([^\n]*)\n/)
    expect(enter?.[1]).toMatch(/finger\.fingerNow\(\)\) return/)
  })

  it('a finger tap neither hovers nor pins a county card', () => {
    expect(county).toMatch(/const enterCounty = \(id: string\) => \{\n {4}if \(finger\.fingerNow\(\)\) return/)
    expect(county).toMatch(/const pinCounty = \(id: string\) => pin\(!touchNow\(\)/)
    expect(county).not.toMatch(/if \(!touch && keepOpen\) pinCounty/)
  })
})
