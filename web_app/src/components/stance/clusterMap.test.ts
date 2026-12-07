import { describe, expect, it } from 'vitest'
import { US_MAX_BOX, boxOf, countLabel, floorZoom, inBox, sitePopupHtml } from './clusterMapMath'

describe('story point map helpers (#2279)', () => {
  it('labels a count exactly under 10,000, else in thousands', () => {
    expect(countLabel(2271)).toBe('2,271')
    expect(countLabel(43_210)).toBe('43k')
  })

  it('never lets the reader zoom out past the country, or more than one step past the fitted view', () => {
    expect(floorZoom(3)).toBe(3)
    expect(floorZoom(8)).toBe(7)
    expect(floorZoom(1)).toBe(3)
    // The national map: no further out than the view it opens on.
    expect(floorZoom(4, 0)).toBe(4)
  })

  it('the pan limit covers Alaska and Hawaii and stops short of the rest of the world', () => {
    expect(inBox(US_MAX_BOX, 61.2, -149.9)).toBe(true) // Anchorage
    expect(inBox(US_MAX_BOX, 21.3, -157.8)).toBe(true) // Honolulu
    expect(inBox(US_MAX_BOX, 51.5, -0.1)).toBe(false) // London
  })

  it('the box around points, or null when there are none', () => {
    expect(boxOf([])).toBeNull()
    expect(boxOf([[33, -87], [34, -86]])).toEqual([33, -87, 34, -86])
  })

  it("a site's popup gives its name, operator, status, place and source, escaped", () => {
    const html = sitePopupHtml({
      name: 'Delta <Forge> 2',
      operator: 'Applied Digital',
      status: 'under_construction',
      city: 'Brookwood',
      address: null,
      stateCode: 'AL',
      sourceName: 'Epoch AI',
      sourceUrl: 'https://epoch.ai/x',
    })
    expect(html).toContain('Delta &lt;Forge&gt; 2')
    expect(html).toContain('Operator: Applied Digital')
    expect(html).toContain('Under construction')
    expect(html).toContain('Brookwood, AL')
    expect(html).toContain('href="https://epoch.ai/x"')
    expect(html).toContain('Source: Epoch AI')
  })

  it('a street address, when the source has one, comes before the city; no link without a URL', () => {
    const html = sitePopupHtml({ name: 'X', operator: null, status: 'operating', city: 'Moncks Corner', address: '100 Main St', stateCode: 'SC', sourceName: 'Registry', sourceUrl: null })
    expect(html).toContain('100 Main St, Moncks Corner, SC')
    expect(html).not.toContain('href=')
    expect(html).not.toContain('Operator')
  })

  it('a source URL that is not http(s) is not linked', () => {
    const html = sitePopupHtml({ name: 'X', operator: null, status: 'planned', city: null, address: null, stateCode: null, sourceName: 'S', sourceUrl: 'javascript:alert(1)' })
    expect(html).not.toContain('href=')
  })
})
