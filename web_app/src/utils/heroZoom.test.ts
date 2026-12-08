import { describe, expect, it, vi } from 'vitest'
import { drillThen, isDrilling, easeOutCubic, easeInOutCubic, frameOfBounds, groupFrame, readViewBox, smoothViewBoxPath, viewBoxPath, widen, HERO_ZOOM_MS, type ViewBox } from './heroZoom'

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

describe('groupFrame', () => {
  const rect = (x: number, y: number, w: number, h: number) => ({
    getAttribute: (n: string) => String({ x, y, width: w, height: h }[n as 'x']),
  })
  const svg = (rects: ReturnType<typeof rect>[]) => ({ querySelectorAll: () => rects }) as unknown as SVGSVGElement

  it('frames the matching boxes with padding, centred on them', () => {
    const f = groupFrame(svg([rect(100, 100, 10, 10), rect(190, 140, 10, 10)]), 'rect', 0.1, 1)
    // Boxes span 100..200 x 100..150 -> 100 x 50, padded 10% a side -> 120 x 60 around (150, 125).
    expect(f).toEqual([90, 95, 120, 60])
  })

  it('never zooms tighter than minSize, and is null when nothing matches', () => {
    expect(groupFrame(svg([rect(10, 10, 4, 4)]), 'rect', 0, 40)).toEqual([-8, -8, 40, 40])
    expect(groupFrame(svg([]), 'rect')).toBeNull()
  })
})

describe('drillThen (#2125)', () => {
  it('runs the switch at once when there is no map to zoom, and never marks a drill', () => {
    const go = vi.fn()
    drillThen(null, { to: [0, 0, 10, 10] }, go)
    expect(go).toHaveBeenCalledTimes(1)
    expect(isDrilling()).toBe(false)
  })

  it('zooms the map first, runs the switch once after it lands, and holds the zoomed frame until a returned promise settles', async () => {
    vi.useFakeTimers()
    let t = 0
    vi.spyOn(performance, 'now').mockImplementation(() => t)
    const raf = (cb: (n: number) => void) => setTimeout(() => cb((t += 100)), 0) as unknown as number
    vi.stubGlobal('window', { requestAnimationFrame: raf, matchMedia: () => ({ matches: false }) })
    const attrs: Record<string, string> = { viewBox: '0 0 100 100' }
    const svg = {
      isConnected: true,
      getAttribute: (n: string) => attrs[n] ?? null,
      setAttribute: (n: string, v: string) => void (attrs[n] = v),
      removeAttribute: (n: string) => void delete attrs[n],
    } as unknown as SVGSVGElement
    let settle: () => void = () => {}
    const go = vi.fn(() => new Promise<void>((r) => (settle = r)))
    drillThen(svg, { to: [40, 40, 10, 10] }, go)
    expect(isDrilling()).toBe(true)
    expect(go).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(1000)
    expect(go).toHaveBeenCalledTimes(1)
    expect(isDrilling()).toBe(false)
    expect(attrs.viewBox).toBe('40 40 10 10') // still zoomed while the switch is pending
    settle()
    await vi.advanceTimersByTimeAsync(100)
    expect(attrs.viewBox).toBe('0 0 100 100') // restored once it settles
    vi.useRealTimers()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })
})

describe('the smooth national -> state flight (#2402)', () => {
  const nation: ViewBox = [-4, -4, 983, 618]
  const state: ViewBox = [700, 400, 160, 180]
  it('is one eased move of about 600 to 800 ms', () => {
    expect(HERO_ZOOM_MS).toBeGreaterThanOrEqual(600)
    expect(HERO_ZOOM_MS).toBeLessThanOrEqual(800)
    expect(easeInOutCubic(0)).toBe(0)
    expect(easeInOutCubic(1)).toBe(1)
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5, 6)
    expect(easeInOutCubic(0.1)).toBeLessThan(0.1)
  })
  it('starts at the old frame, lands on the new one and keeps its width between them', () => {
    const at = smoothViewBoxPath(nation, state)
    expect(at(0)).toEqual(nation)
    expect(at(1)).toEqual(state)
    for (const t of [0.2, 0.5, 0.8]) {
      const [, , w, h] = at(t)
      expect(w).toBeGreaterThan(0)
      expect(h).toBeGreaterThan(0)
      expect(Number.isFinite(w + h)).toBe(true)
    }
    expect(at(0.5)[2]).toBeLessThan(nation[2])
    expect(at(0.5)[2]).toBeGreaterThan(state[2])
  })
})

describe('frameOfBounds', () => {
  it('pads the box and never goes under the minimum', () => {
    expect(frameOfBounds([0, 0, 100, 50], 0.1, 10)).toEqual([-10, -5, 120, 60])
    expect(frameOfBounds([10, 10, 12, 12], 0.1, 40)).toEqual([-9, -9, 40, 40])
  })
})
