import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MARK_STYLE, markPath, siteKey, siteMark, siteTitle, type MapSite } from './siteMarkers'
import SiteMarks, { MARK_SCALE } from './SiteMarks'
import { Swatch } from '../chart/ChartFrame'

const site = (id: string, status: string, hasStructure = false, lon = -86.8, lat = 33.4): MapSite =>
  ({ id, name: id, status, latitude: lat, longitude: lon, operator: null, stateCode: 'AL', sourceName: null, license: null, hasStructure }) as MapSite

describe('siteMark (#2845)', () => {
  it('operating with a matched building is a building; without, a diamond; construction a triangle; planned an outline', () => {
    expect(siteMark(site('a', 'operating', true))).toBe('building')
    expect(siteMark(site('b', 'operating'))).toBe('operating')
    expect(siteMark(site('c', 'under_construction', true))).toBe('construction')
    expect(siteMark(site('d', 'planned', true))).toBe('planned')
    expect(MARK_STYLE.building.shape).toBe('square')
    expect(MARK_STYLE.operating.shape).toBe('diamond')
    expect(MARK_STYLE.construction.shape).toBe('triangle')
    expect(MARK_STYLE.planned.shape).toBe('diamond-outline')
  })

  it('each mark has its own shape, so colour is never the only difference', () => {
    const shapes = (['building', 'operating', 'construction', 'planned'] as const).map((m) => MARK_STYLE[m].shape)
    expect(new Set(shapes).size).toBe(4)
  })

  it('the key lists each mark drawn with its count, in the mark shape, and none with no sites', () => {
    const key = siteKey([site('a', 'operating', true), site('b', 'operating', true), site('c', 'operating'), site('d', 'under_construction')])
    expect(key.map((k) => [k.label, k.shape])).toEqual([
      ['Data center site, operating, building mapped (2)', 'square'],
      ['Data center site, operating (1)', 'diamond'],
      ['Data center site, under construction (1)', 'triangle'],
    ])
  })

  it('the hover title says when the building is mapped', () => {
    expect(siteTitle(site('X', 'operating', true))).toContain('operating, building mapped')
  })

  it('the state map draws each site with its mark', () => {
    const marks = [site('a', 'operating', true, -86.0), site('b', 'under_construction', false, -87.5)].map((s, i) => ({ site: s, x: i * 100, y: 50 }))
    const html = renderToStaticMarkup(<svg><SiteMarks marks={marks as never} unit={4} near={1} /></svg>)
    expect(html).toContain('data-site-mark="building"')
    expect(html).toContain('data-site-mark="construction"')
    expect(html).toContain(`d="${markPath('square', 0, 50, 4 * 0.9 * MARK_SCALE)}"`)
    expect(MARK_SCALE).toBeGreaterThanOrEqual(1.5)
  })

  it('the key has a triangle swatch', () => {
    expect(renderToStaticMarkup(<Swatch item={{ key: 't', label: 'x', color: '#52796F', shape: 'triangle' }} />)).toContain('polygon(50% 0, 100% 100%, 0 100%)')
  })

  it('each status has its own colour too, the building pin matches its outline, and none is teal or red (#2902)', async () => {
    const { BOX_COLORS } = await import('../home/storyColors')
    const { OUTLINE_STROKE } = await import('./siteStreet')
    const body = (m: 'building' | 'operating' | 'construction' | 'planned') => (MARK_STYLE[m].shape === 'diamond-outline' ? '#ffffff' : MARK_STYLE[m].fill).toLowerCase()
    const colours = (['building', 'operating', 'construction', 'planned'] as const).map(body)
    expect(new Set(colours).size).toBe(4)
    expect(MARK_STYLE.building.fill).toBe(OUTLINE_STROKE)
    const sides = Object.values(BOX_COLORS as Record<string, string>).map((c) => String(c).toLowerCase())
    for (const c of colours) expect(sides).not.toContain(c)
  })

  it('operating is blue, under construction orange, and no filled pin is the cluster slate (#3108)', async () => {
    const { CLUSTER_FILL, BUILDING_INK, OPERATING_INK, CONSTRUCTION_INK, SITE_STYLE } = await import('./siteMarkers')
    expect(MARK_STYLE.building.fill).toBe(BUILDING_INK)
    expect(MARK_STYLE.operating.fill).toBe(OPERATING_INK)
    expect(MARK_STYLE.construction.fill).toBe(CONSTRUCTION_INK)
    expect(SITE_STYLE.operating.fill).toBe(OPERATING_INK)
    expect(SITE_STYLE.under_construction.fill).toBe(CONSTRUCTION_INK)
    for (const m of ['building', 'operating', 'construction'] as const) expect(MARK_STYLE[m].fill.toLowerCase()).not.toBe(CLUSTER_FILL.toLowerCase())
  })
})
