import { describe, expect, it } from 'vitest'
import { colorFromT } from './censusMapTransforms'

/** WCAG relative luminance of an `rgb(r,g,b)` string. */
function luminance(css: string): number {
  const [r, g, b] = (css.match(/\d+/g) ?? []).map(Number).map((v) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
}

describe('census choropleth ramp (#2258)', () => {
  it('gets strictly darker as the value rises', () => {
    const samples = Array.from({ length: 51 }, (_, i) => luminance(colorFromT(i / 50)))
    for (let i = 1; i < samples.length; i++) expect(samples[i]!).toBeLessThan(samples[i - 1]!)
  })
  it('keeps the low end visible against a pale panel and the high end dark', () => {
    expect(luminance(colorFromT(0))).toBeLessThan(0.6)
    expect(luminance(colorFromT(1))).toBeLessThan(0.05)
  })
  it('stays one teal hue (green and blue lead together, red trails at every step)', () => {
    for (let i = 0; i <= 10; i++) {
      const [r, g, b] = (colorFromT(i / 10).match(/\d+/g) ?? []).map(Number)
      expect(Math.abs(b! - g!)).toBeLessThanOrEqual(5)
      expect(Math.min(g!, b!)).toBeGreaterThan(r! + 30)
    }
  })
  it('keeps the no-figure grey', () => {
    expect(colorFromT(null)).toBe('#e2e8f0')
  })
})
