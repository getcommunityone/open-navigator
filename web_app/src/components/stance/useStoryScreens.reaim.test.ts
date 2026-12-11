import { describe, expect, it } from 'vitest'
import { reaim } from './useStoryScreens'

describe('reaim (#1351)', () => {
  it('leaves the page alone when the screen is where it was aimed and the page is on it', () => {
    expect(reaim(4221, 4221, 4221, true)).toBeNull()
  })
  it('re-aims when the screens moved under the jump, even while the page is still moving', () => {
    expect(reaim(4221, 4500, 4300, false)).toBe(4500)
  })
  it('re-aims when the page stopped short of the screen', () => {
    expect(reaim(4221, 4221, 3940, true)).toBe(4221)
  })
  it('waits while a jump on the right target is still scrolling', () => {
    expect(reaim(4221, 4221, 3940, false)).toBeNull()
  })
  it('does nothing when the screen is not in the page', () => {
    expect(reaim(4221, null, 0, true)).toBeNull()
  })
})
