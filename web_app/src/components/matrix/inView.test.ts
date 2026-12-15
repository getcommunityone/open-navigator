import { describe, expect, it } from 'vitest'
import { inViewStep, titleStep, type InViewState } from './hooks'

const at = (ratio: number, extra: { rootH?: number; rectH?: number } = {}) => ({
  isIntersecting: ratio > 0,
  intersectionRatio: ratio,
  rootBounds: extra.rootH != null ? ({ height: extra.rootH } as DOMRectReadOnly) : null,
  intersectionRect: { height: extra.rectH ?? 0 } as DOMRectReadOnly,
})
const run = (ratios: Parameters<typeof at>[]) =>
  ratios.reduce<InViewState[]>((acc, r) => [...acc, inViewStep(acc[acc.length - 1]!, at(...r))], [{ live: false, away: false, seen: false }]).slice(1)

describe('screens that arrive and leave (#920)', () => {
  it('is live in view, away only after it was live and then left the window completely', () => {
    const steps = run([[0.1], [0.3], [0.1], [0], [0.1], [0.4]]).map(({ live, away }) => [live, away])
    expect(steps).toEqual([
      [false, false], // coming into view, not yet a quarter
      [true, false], // arrived
      [false, false], // leaving: fades
      [false, true], // gone: its entrance resets
      [false, true], // coming back, still faded: the intro waits
      [true, false], // back: plays again as it rises in
    ])
  })

  it('a screen never seen live is not away', () => {
    expect(run([[0.1], [0]])[1]).toMatchObject({ live: false, away: false })
  })

  it('counts a screen taller than four windows as live while it fills half the window', () => {
    expect(run([[0.12, { rootH: 800, rectH: 600 }]])[0]!.live).toBe(true)
    expect(run([[0.12, { rootH: 800, rectH: 300 }]])[0]!.live).toBe(false)
  })

  it('shows a title at 20% and takes it back only once it has left, so the entrance replays on return', () => {
    const seq = [0.25, 0.05, 0, 0.3].reduce<boolean[]>((acc, r) => [...acc, titleStep(acc[acc.length - 1] ?? false, { isIntersecting: r > 0, intersectionRatio: r })], [])
    expect(seq).toEqual([true, true, false, true])
  })
})
