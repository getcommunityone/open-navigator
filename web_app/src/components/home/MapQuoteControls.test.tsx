import { renderToStaticMarkup } from 'react-dom/server'
import { createRef } from 'react'
import { describe, expect, it } from 'vitest'
import MapQuoteControls, { PILL_GAP, bboxInWrap, controlsPosition } from './MapQuoteControls'

// #3197: the quote card's Previous / Next / sound controls sit on the map beside the place the card plays.
describe('controlsPosition', () => {
  const frame = { width: 800, height: 500 }
  const pill = { width: 120, height: 30 }

  it('centres the pill just under the place', () => {
    const p = controlsPosition({ left: 300, top: 100, width: 100, height: 60 }, frame, pill)
    expect(p).toEqual({ left: 290, top: 160 + PILL_GAP, placed: 'below' })
  })

  it('flips above a place at the bottom of the map', () => {
    const p = controlsPosition({ left: 300, top: 440, width: 100, height: 50 }, frame, pill)
    expect(p.placed).toBe('above')
    expect(p.top).toBe(440 - 30 - PILL_GAP)
  })

  it('keeps the pill inside the frame at the left and right edges', () => {
    expect(controlsPosition({ left: 0, top: 100, width: 20, height: 20 }, frame, pill).left).toBe(0)
    expect(controlsPosition({ left: 790, top: 100, width: 10, height: 20 }, frame, pill).left).toBe(800 - 120)
  })

  it('stays below and clamps when there is no room either way', () => {
    const p = controlsPosition({ left: 300, top: 5, width: 100, height: 480 }, frame, pill)
    expect(p.placed).toBe('below')
    expect(p.top).toBe(500 - 30)
  })
})

describe('bboxInWrap', () => {
  const wrap = { getBoundingClientRect: () => ({ left: 100, top: 200 }) } as unknown as HTMLElement

  it('maps a user-unit box to pixels inside the wrapper', () => {
    const svg = { getScreenCTM: () => ({ a: 2, b: 0, c: 0, d: 2, e: 110, f: 220 }) } as unknown as SVGSVGElement
    expect(bboxInWrap(svg, wrap, [10, 20, 30, 50])).toEqual({ left: 30, top: 60, width: 40, height: 60 })
  })

  it('gives nothing when the svg has no screen matrix yet', () => {
    const svg = { getScreenCTM: () => null } as unknown as SVGSVGElement
    expect(bboxInWrap(svg, wrap, [0, 0, 1, 1])).toBeNull()
  })
})

describe('MapQuoteControls', () => {
  const pill = (p: { step: number; total: number; sound?: boolean; showSound: boolean }) =>
    renderToStaticMarkup(
      <MapQuoteControls
        svgRef={createRef<SVGSVGElement>()}
        wrapRef={createRef<HTMLDivElement>()}
        bbox={[0, 0, 10, 10]}
        step={p.step}
        total={p.total}
        onStep={() => {}}
        sound={p.sound ?? false}
        onSound={() => {}}
        showSound={p.showSound}
        placeName="Texas"
        onHold={() => {}}
      />,
    )

  it('says which quote it is and names the place for screen readers', () => {
    const h = pill({ step: 1, total: 3, showSound: true })
    expect(h.replace(/<!-- -->/g, '')).toMatch(/>\s*2 of 3\s*</)
    expect(h).toContain('aria-label="Quotes from Texas"')
    expect(h).toContain('aria-label="Previous quote"')
    expect(h).toContain('aria-label="Next quote"')
  })

  it('disables Next on the last quote and Previous on the first', () => {
    const last = pill({ step: 2, total: 3, showSound: false })
    expect(last).toMatch(/disabled=""[^>]*aria-label="Next quote"/)
    expect(last).not.toMatch(/disabled=""[^>]*aria-label="Previous quote"/)
    expect(pill({ step: 0, total: 3, showSound: false })).toMatch(/disabled=""[^>]*aria-label="Previous quote"/)
  })

  it('shows the sound state, and only the sound button for a single quote', () => {
    const h = pill({ step: 0, total: 1, sound: true, showSound: true })
    expect(h).toContain('aria-pressed="true"')
    expect(h).toContain('Turn sound off')
    expect(h).not.toContain('Next quote')
  })

  it('draws nothing for one quote with no recording playing', () => {
    expect(pill({ step: 0, total: 1, showSound: false })).toBe('')
  })
})
