import { describe, expect, it } from 'vitest'
import { filledSvgHeight, fitHeightOf, registerFitHeight } from './chartFitHeight'

const el = () => ({}) as unknown as Element

describe('a chart tells the phone fit how tall it would be at another width (#1731)', () => {
  it('answers for a chart that registered, with the element its width is read from', () => {
    const svg = el()
    const host = el()
    registerFitHeight(svg, host, (w) => w / 2)
    const found = fitHeightOf(svg)
    expect(found?.host).toBe(host)
    expect(found?.heightAt(340)).toBe(170)
  })

  it('has no answer for a chart that never registered, or one that has gone', () => {
    const svg = el()
    expect(fitHeightOf(svg)).toBeUndefined()
    const gone = registerFitHeight(svg, el(), (w) => w)
    gone()
    expect(fitHeightOf(svg)).toBeUndefined()
  })

  it('does nothing for a chart that is not in the page yet', () => {
    expect(() => registerFitHeight(null, null, (w) => w)()).not.toThrow()
  })

  it('passes on the chart\'s own way of taking a new width at once, when it gives one', () => {
    const svg = el()
    let taken = 0
    registerFitHeight(svg, el(), (w) => w, () => taken++)
    fitHeightOf(svg)?.resync?.()
    expect(taken).toBe(1)
    // A chart that gives none is simply drawn a frame later, as before.
    const plain = el()
    registerFitHeight(plain, el(), (w) => w)
    expect(fitHeightOf(plain)?.resync).toBeUndefined()
  })

  it('keeps the newer answer when a chart registers again before the older one is withdrawn', () => {
    const svg = el()
    const host = el()
    const older = registerFitHeight(svg, host, () => 100)
    registerFitHeight(svg, host, () => 200)
    older()
    expect(fitHeightOf(svg)?.heightAt(340)).toBe(200)
  })
})

describe('filledSvgHeight: how tall a drawing of a fixed height stands in a box it fills (#1359)', () => {
  it('is the drawing\'s own height when the box is at least as wide as the narrowest drawing', () => {
    // The trend chart is always 240 tall in a drawing as wide as its box.
    expect(filledSvgHeight(340, 240, 280)).toBe(240)
    expect(filledSvgHeight(618, 240, 280)).toBe(240)
  })

  it('shrinks with the box when the box is narrower than the narrowest drawing', () => {
    expect(filledSvgHeight(140, 240, 280)).toBe(120)
  })

  it('has no height in a box with no width', () => {
    expect(filledSvgHeight(0, 240, 280)).toBe(0)
  })
})
