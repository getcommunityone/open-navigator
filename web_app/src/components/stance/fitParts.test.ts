import { describe, expect, it } from 'vitest'
import { partsAfterDrawing, wrapperShowsNothing } from './fitParts'

describe('partsAfterDrawing: what a figure can leave behind "More on this screen" (#1359)', () => {
  const part = (name: string, drawing = false) => ({ name, drawing })
  const names = (ps: { name: string }[]) => ps.map((p) => p.name)

  it('is everything after the figure\'s drawing: notes, hints, the caption, buttons, later charts', () => {
    const parts = [part('chart', true), part('note'), part('keys hint'), part('table button'), part('caption'), part('table button 2')]
    expect(names(partsAfterDrawing(parts, (p) => p.drawing))).toEqual(['note', 'keys hint', 'table button', 'caption', 'table button 2'])
  })

  it('never includes the drawing or what stands before it: a title is not left over a chart that waits', () => {
    const parts = [part('peak line'), part('chart', true), part('note')]
    expect(names(partsAfterDrawing(parts, (p) => p.drawing))).toEqual(['note'])
  })

  it('counts a second chart as a later part: the first drawing is the one that stays', () => {
    const parts = [part('trend', true), part('note'), part('squares', true), part('caption')]
    expect(names(partsAfterDrawing(parts, (p) => p.drawing))).toEqual(['note', 'squares', 'caption'])
  })

  it('leaves a figure with no drawing whole: there is nothing to say which part is the point', () => {
    expect(partsAfterDrawing([part('a'), part('b')], (p) => p.drawing)).toEqual([])
    expect(partsAfterDrawing([], () => true)).toEqual([])
  })
})

describe('wrapperShowsNothing: a wrapper whose parts all wait is not left as an empty box (#1359)', () => {
  it('is true when every part is hidden or has no height', () => {
    expect(wrapperShowsNothing([{ hidden: true, height: 0 }, { hidden: true, height: 0 }])).toBe(true)
    expect(wrapperShowsNothing([{ hidden: true, height: 0 }, { hidden: false, height: 0 }])).toBe(true)
  })

  it('is false while one part still shows', () => {
    expect(wrapperShowsNothing([{ hidden: true, height: 0 }, { hidden: false, height: 32 }])).toBe(false)
  })

  it('is false for a wrapper with no parts: its own text may be what it shows', () => {
    expect(wrapperShowsNothing([])).toBe(false)
  })
})

describe('wrapperShowsNothing: a heading never stands alone on a phone (#4566, as #4503 on desktop)', () => {
  it('is true when only a heading is left and its list waits', () => {
    expect(wrapperShowsNothing([{ hidden: false, height: 24, heading: true }, { hidden: true, height: 0 }])).toBe(true)
  })
  it('is false for a heading alone, or a heading over a part that still shows', () => {
    expect(wrapperShowsNothing([{ hidden: false, height: 24, heading: true }])).toBe(false)
    expect(wrapperShowsNothing([{ hidden: false, height: 24, heading: true }, { hidden: false, height: 40 }])).toBe(false)
  })
})
