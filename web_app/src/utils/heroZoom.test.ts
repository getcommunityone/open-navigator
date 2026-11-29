import { describe, expect, it } from 'vitest'
import { easeOutCubic, readViewBox, viewBoxPath, widen, type ViewBox } from './heroZoom'

describe('easeOutCubic', () => {
  it('runs 0 to 1 with a fast start, clamped', () => {
    expect(easeOutCubic(0)).toBe(0)
    expect(easeOutCubic(1)).toBe(1)
    expect(easeOutCubic(-1)).toBe(0)
    expect(easeOutCubic(2)).toBe(1)
    expect(easeOutCubic(0.25)).toBeGreaterThan(0.5)
  })
})

describe('widen', () => {
  it('grows a frame around its centre', () => {
    expect(widen([0, 0, 100, 50], 2)).toEqual([-50, -25, 200, 100])
  })
})

describe('readViewBox', () => {
  const el = (v: string | null) => ({ getAttribute: (n: string) => (n === 'viewBox' ? v : null) }) as unknown as Element
  it('parses spaces and commas', () => {
    expect(readViewBox(el('-4 -4,983 618'))).toEqual([-4, -4, 983, 618])
  })
  it('rejects a missing or empty one', () => {
    expect(readViewBox(el(null))).toBeNull()
    expect(readViewBox(el('0 0 0 10'))).toBeNull()
  })
})

describe('viewBoxPath', () => {
  const nation: ViewBox = [-4, -4, 983, 618]
  const florida: ViewBox = [700, 400, 160, 180]
  const close = (a: ViewBox, b: ViewBox) => a.forEach((n, i) => expect(n).toBeCloseTo(b[i]!, 6))

  it('starts at the old frame and ends at the new one', () => {
    const at = viewBoxPath(nation, florida)
    close(at(0), nation)
    close(at(1), florida)
  })

  it('zooms in: the frame only shrinks on the way into a state', () => {
    const at = viewBoxPath(nation, florida)
    let w = Infinity
    for (let t = 0; t <= 1.0001; t += 0.1) {
      const b = at(Math.min(1, t))
      expect(b[2]).toBeLessThanOrEqual(w + 1e-6)
      w = b[2]
    }
  })

  it('zooms out: the reverse path only grows the frame back to the country', () => {
    const at = viewBoxPath(florida, nation)
    let w = 0
    for (let t = 0; t <= 1.0001; t += 0.1) {
      const b = at(Math.min(1, t))
      expect(b[2]).toBeGreaterThanOrEqual(w - 1e-6)
      w = b[2]
    }
    close(at(1), nation)
  })

  it('is straight: no pull-back wider than the country on the way into a state', () => {
    const at = viewBoxPath(nation, florida)
    for (let t = 0; t <= 1.0001; t += 0.05) expect(at(Math.min(1, t))[2]).toBeLessThanOrEqual(nation[2] + 1e-6)
  })

  it('a same-size move pans linearly', () => {
    const at = viewBoxPath([0, 0, 10, 10], [10, 0, 10, 10])
    close(at(0.5), [5, 0, 10, 10])
  })
})
