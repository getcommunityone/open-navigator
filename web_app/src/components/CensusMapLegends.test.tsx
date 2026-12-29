import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { BUBBLE_RADII, colorFromT } from '../utils/censusMapTransforms'
import { BubbleLegend, ChoroplethLegend } from './CensusMapLegends'

const format = (v: number) => `${Math.round(v)}u`
const key = (over: Partial<Parameters<typeof ChoroplethLegend>[0]> = {}) =>
  renderToStaticMarkup(<ChoroplethLegend min={10} max={50} scale="linear" format={format} among="states" figures={[2, 20, 40, 90]} values={3} {...over} />)

describe('the map key (#5538)', () => {
  it('runs from the lowest colour on the map to the highest', () => {
    const html = key()
    expect(html).toContain(`${colorFromT(0)} 0%`)
    expect(html).toContain(`${colorFromT(1)} 100%`)
  })

  it('writes the values under the scale: three on a phone, five on a computer', () => {
    expect([...key().matchAll(/(\d+)u/g)].map((m) => m[1])).toEqual(['10', '30', '50'])
    expect([...key({ values: 5 }).matchAll(/(\d+)u/g)].map((m) => m[1])).toEqual(['10', '20', '30', '40', '50'])
  })

  it('says "or less" and "or more" only at an end where a figure lies past the colours', () => {
    expect(key()).toMatch(/10u\s*or less/)
    expect(key()).toMatch(/50u\s*or more/)
    expect(key({ figures: [10, 30, 50] })).not.toMatch(/or less|or more/)
    const highOnly = key({ figures: [10, 30, 60] })
    expect(highOnly).not.toContain('or less')
    expect(highOnly).toMatch(/50u\s*or more/)
  })

  it('shows no scale when there is nothing to compare', () => {
    const none = key({ figures: [], min: 0, max: 1 })
    expect(none).not.toMatch(/\du|linear-gradient|Darker/)
    expect(none).toContain('No figure')
    const one = key({ figures: [30], min: 0, max: 1 })
    expect(one).not.toMatch(/linear-gradient|Darker|or less|or more/)
    // The one place is drawn in the colour the map gives it.
    expect(one).toMatch(new RegExp(`background:${colorFromT(1).replace(/[()]/g, '\\$&')}`))
    expect(one).toContain('the only figure on this map')
    expect(key({ figures: [30, 30], min: 27, max: 33 })).toContain('in every place with a figure')
  })

  it('says what darker means for each kind of number', () => {
    expect(key()).toContain('Darker is higher, among states.')
    expect(key({ valueMode: 'yoy' })).toContain('Darker is a larger increase, among states.')
    expect(key({ valueMode: 'vs_natl' })).toContain('Darker is further above the U.S. figure, among states.')
    expect(key({ direction: 'Darker came up in a larger share of meetings.' })).toContain('Darker came up in a larger share of meetings.')
  })

  it('names the colour of a place with no figure, in that colour', () => {
    expect(key()).toMatch(new RegExp(`background:${colorFromT(null)}"[^>]*></span>No figure`))
    expect(key({ none: 'Too few meetings' })).toContain('Too few meetings')
  })

  it('draws three circles, small to large, for the bubble map', () => {
    const html = renderToStaticMarkup(<BubbleLegend min={0} max={100} scale="linear" format={format} radii={BUBBLE_RADII.nation} figures={[0, 40, 100]} />)
    const widths = [...html.matchAll(/width:([\d.]+)px/g)].map((m) => Number(m[1]))
    expect(widths).toHaveLength(3)
    expect(widths[0]).toBeLessThan(widths[1]!)
    expect(widths[1]).toBeLessThan(widths[2]!)
    // The map's own circles run from 4 to 20 pixels, so the key's stay inside that.
    expect(Math.max(...widths)).toBeLessThanOrEqual(2 * BUBBLE_RADII.nation[1])
    expect(html).toContain('A bigger, greener circle is a higher figure.')
    expect(renderToStaticMarkup(<BubbleLegend min={0} max={1} scale="linear" format={format} radii={BUBBLE_RADII.place} figures={[]} />)).toContain('No circles')
  })
})
