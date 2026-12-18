import { describe, expect, it } from 'vitest'
import { US_MAX_BOX, boxOf, countLabel, floorZoom, inBox, mergeClose, paddedBbox, sitePopupHtml } from './clusterMapMath'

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

describe('paddedBbox (#2308)', () => {
  it('pads the view by half its size each way and rounds to 2 decimals', () => {
    expect(paddedBbox({ west: -100, south: 30, east: -90, north: 40 })).toEqual([-105, 25, -85, 45])
    expect(paddedBbox({ west: -87.5691, south: 33.2011, east: -87.5, north: 33.25 })).toEqual([-87.61, 33.17, -87.46, 33.28])
  })
  it('always holds the whole view, also at street level where the view is narrower than the rounding (#4022)', () => {
    const view = { west: -84.3862, south: 33.7471, east: -84.3843, north: 33.7484 }
    const [w, s, e, n] = paddedBbox(view)
    expect(w).toBeLessThanOrEqual(view.west)
    expect(s).toBeLessThanOrEqual(view.south)
    expect(e).toBeGreaterThanOrEqual(view.east)
    expect(n).toBeGreaterThanOrEqual(view.north)
  })
  it('clamps to the range the server accepts', () => {
    expect(paddedBbox({ west: -179, south: -80, east: 179, north: 84 })).toEqual([-180, -85, 180, 85])
  })
})

describe('mergeClose (#2308)', () => {
  const c = (x: number, y: number, count: number, item: string | null = null) => ({ x, y, lat: y, lon: x, count, item })
  it('merges bubbles closer than the gap into the largest, with the count-weighted centre', () => {
    const out = mergeClose([c(0, 0, 3), c(10, 0, 1, 'node/1'), c(100, 0, 5)], 48)
    expect(out).toHaveLength(2)
    expect(out[0]).toMatchObject({ count: 5, x: 100 })
    expect(out[1]).toMatchObject({ count: 4, lat: 0, lon: 2.5, item: null })
  })
  it('leaves bubbles apart, and a lone camera keeps its item', () => {
    const out = mergeClose([c(0, 0, 1, 'node/1'), c(60, 0, 1, 'node/2')], 48)
    expect(out.map((o) => o.item)).toEqual(['node/1', 'node/2'])
  })
})
