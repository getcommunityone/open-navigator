import { describe, expect, it } from 'vitest'
import { CLUSTER_KEY, MARK_STYLE, noMapLocationLine, siteLayerKey, spreadBubbles, type MapSite } from './siteMarkers'
import { LOCATIONS_COUNTY_FILL, countyFillWithLocations } from '../home/locationsLayer'
import { MEETINGS_NONE } from '../home/shapeMeasure'

const site = (id: string, status: string): MapSite => ({ id, name: id, status, latitude: 1, longitude: 1, operator: null, sourceName: null, license: null })

describe('#2792 locations layer', () => {
  it('draws counties one plain colour when locations are on, and defers otherwise', () => {
    expect(LOCATIONS_COUNTY_FILL).toBe(MEETINGS_NONE)
    expect(countyFillWithLocations(true, () => '#ff00ff')).toBe(MEETINGS_NONE)
    expect(countyFillWithLocations(false, () => '#ff00ff')).toBe('#ff00ff')
  })

  it('key lists the group circle only when sites are grouped, from the map constants', () => {
    const close = [{ site: site('a', 'operating'), x: 0, y: 0 }, { site: site('b', 'planned'), x: 1, y: 0 }]
    const keys = siteLayerKey(close, 5)
    expect(keys.map((k) => k.key)).toEqual(['site-operating', 'site-planned', 'site-cluster'])
    expect(keys[keys.length - 1]).toBe(CLUSTER_KEY)
    const far = [{ site: close[0]!.site, x: 0, y: 0 }, { site: close[1]!.site, x: 100, y: 0 }]
    expect(siteLayerKey(far, 5).some((k) => k.key === 'site-cluster')).toBe(false)
  })

  it('says how many sites are not shown on the map, from real counts only', () => {
    expect(noMapLocationLine('Alabama', 28, 26)).toBe("2 of Alabama's 28 sites aren't shown on the map.")
    expect(noMapLocationLine('Alabama', 28, 27)).toBe("1 of Alabama's 28 sites isn't shown on the map.")
    expect(noMapLocationLine('Alabama', 26, 26)).toBeNull()
    expect(noMapLocationLine('Alabama', null, 26)).toBeNull()
    expect(noMapLocationLine('Alabama', 28, undefined)).toBeNull()
  })

  it('the three statuses draw different marks', () => {
    const shapes = [MARK_STYLE.operating, MARK_STYLE.construction, MARK_STYLE.planned].map((m) => `${m.shape}|${m.fill}|${m.stroke}`)
    expect(new Set(shapes).size).toBe(3)
    expect(new Set([MARK_STYLE.operating.shape, MARK_STYLE.construction.shape, MARK_STYLE.planned.shape]).size).toBe(3)
  })

  it('spreads overlapping state circles apart and leaves clear ones alone', () => {
    const b = [{ x: 0, y: 0, r: 10 }, { x: 5, y: 0, r: 10 }, { x: 100, y: 100, r: 10 }]
    const out = spreadBubbles(b, 1)
    expect(Math.hypot(out[1]!.x - out[0]!.x, out[1]!.y - out[0]!.y)).toBeGreaterThanOrEqual(20.99)
    expect(out[2]).toEqual(b[2])
  })
})
