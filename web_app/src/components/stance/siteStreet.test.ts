import { describe, expect, it } from 'vitest'
import { CLUSTER_MIN, PIN_H, PIN_HEAD_Y, PIN_W, OUTLINE_FILL, OUTLINE_STROKE, FOCUS_ZOOM, LABEL_ZOOM, OUTLINE_CAP, OUTLINE_ZOOM, sitePinHtml, labelsShown, outlineStyle, outlinesShown, outlinesToFetch, labelsToKeep, labelPriority } from './siteStreet'
import { MARK_STYLE, SITE_INK, markPath, type MapSite } from './siteMarkers'

const site = (id: string, lon: number, lat: number, status = 'operating', hasStructure = true): MapSite =>
  ({ id, name: id, status, latitude: lat, longitude: lon, operator: null, stateCode: 'TX', sourceName: null, license: null, hasStructure }) as MapSite
const DALLAS: readonly [number, number, number, number] = [-97.0, 32.6, -96.5, 33.1]

describe('street drill zoom rules (#2563)', () => {
  it('names show from city-street zoom; outlines from a few blocks; a single site opens closer than both', () => {
    expect(labelsShown(LABEL_ZOOM - 0.25)).toBe(false)
    expect(labelsShown(LABEL_ZOOM)).toBe(true)
    expect(outlinesShown(OUTLINE_ZOOM - 0.25)).toBe(false)
    expect(outlinesShown(OUTLINE_ZOOM)).toBe(true)
    expect(FOCUS_ZOOM).toBeGreaterThan(OUTLINE_ZOOM)
    expect(OUTLINE_ZOOM).toBeGreaterThan(LABEL_ZOOM)
  })
})

describe('which building outlines to fetch (#2563)', () => {
  const sites = [
    site('a', -96.7, 32.9),
    site('b', -96.8, 32.8, 'operating', false), // no matched building
    site('c', -96.6, 33.0, 'planned'), // the building on a planned site's spot is not the data center
    site('d', -96.9, 32.7, 'under_construction'),
    site('e', -95.0, 30.0), // Houston: outside the view
  ]

  it('nothing below outline zoom', () => {
    expect(outlinesToFetch(sites, DALLAS, OUTLINE_ZOOM - 1, new Set())).toEqual([])
  })

  it('only operating sites with a matched building, inside the view', () => {
    expect(outlinesToFetch(sites, DALLAS, OUTLINE_ZOOM, new Set())).toEqual(['a'])
  })

  it('never asks twice for the same site', () => {
    expect(outlinesToFetch(sites, DALLAS, OUTLINE_ZOOM, new Set(['a']))).toEqual([])
  })

  it('caps one view, in a stable order, and a new view can still ask for more', () => {
    const many = Array.from({ length: OUTLINE_CAP + 15 }, (_, i) => site(`s${String(i).padStart(3, '0')}`, -96.7 + i * 0.001, 32.9))
    const first = outlinesToFetch(many, DALLAS, OUTLINE_ZOOM, new Set())
    expect(first).toHaveLength(OUTLINE_CAP)
    expect(first).toEqual([...first].sort())
    const next = outlinesToFetch(many, DALLAS, OUTLINE_ZOOM, new Set(first))
    expect(next).toHaveLength(15)
    expect(next.some((id) => first.includes(id))).toBe(false)
  })
})

describe('street drill marks (#2563)', () => {
  it('outlines are blue like the building pin, not the site ink that blends into the base map, and never teal (#2813)', () => {
    expect(outlineStyle()).toMatchObject({ color: OUTLINE_STROKE, fillColor: OUTLINE_FILL })
    expect(OUTLINE_STROKE).not.toBe(SITE_INK)
    expect(OUTLINE_FILL).not.toBe(SITE_INK)
    expect(outlineStyle().fillOpacity).toBeGreaterThanOrEqual(0.4)
  })
  it('pins carry the same mark, shape and colours as the state map and the key (#2845)', () => {
    const cases = [
      [{ status: 'operating', hasStructure: true }, 'building'],
      [{ status: 'operating', hasStructure: false }, 'operating'],
      [{ status: 'under_construction', hasStructure: true }, 'construction'],
      [{ status: 'planned', hasStructure: false }, 'planned'],
    ] as const
    for (const [site, mark] of cases) {
      const html = sitePinHtml(site)
      const st = MARK_STYLE[mark]
      expect(html).toContain(`data-pin-mark="${mark}"`)
      expect(html).toContain(`fill="${st.fill}"`)
      expect(html).toContain(`d="${markPath(st.shape, PIN_W / 2, PIN_HEAD_Y, 6.5)}"`)
      expect(html).toContain(`fill="${st.shape === 'diamond-outline' ? '#ffffff' : st.fill}"`)
    }
  })
})

describe('street drill pins are big enough to see and hit (#2831, #2886)', () => {
  it('a teardrop pin at least 28 x 36 px, the whole pin the click target; numbered circles at least 36 px', () => {
    expect(PIN_W).toBeGreaterThanOrEqual(28)
    expect(PIN_H).toBeGreaterThanOrEqual(36)
    expect(PIN_H).toBeGreaterThan(PIN_W)
    expect(PIN_HEAD_Y).toBeLessThan(PIN_H / 2)
    expect(CLUSTER_MIN).toBeGreaterThanOrEqual(36)
    const html = sitePinHtml({ status: 'operating', hasStructure: false })
    expect(html).toContain(`width:${PIN_W}px;height:${PIN_H}px`)
    expect(html).toContain('site-pin-body')
    expect(html).toContain('drop-shadow')
  })
})

describe('labelsToKeep (#2812)', () => {
  const box = (id: string, x: number, priority = 0, y = 0, w = 100, h = 20) => ({ id, x, y, w, h, priority })
  it('keeps the higher priority of an overlapping pair', () => {
    expect([...labelsToKeep([box('low', 10, 1), box('high', 50, 0)])]).toEqual(['high'])
  })
  it('keeps both when they do not overlap', () => {
    expect(labelsToKeep([box('a', 0), box('b', 200), box('c', 0, 0, 100)])).toEqual(new Set(['a', 'b', 'c']))
  })
  it('does not depend on input order', () => {
    const bs = [box('b', 50), box('a', 0), box('c', 400)]
    expect(labelsToKeep(bs)).toEqual(labelsToKeep([...bs].reverse()))
    expect(labelsToKeep(bs)).toEqual(new Set(['a', 'c']))
  })
  it('keeps A and C of a chain where A hits B and B hits C', () => {
    expect(labelsToKeep([box('A', 0), box('B', 80), box('C', 160)])).toEqual(new Set(['A', 'C']))
  })
  it('ranks operating with a building first, planned last', () => {
    const p = (status: string, hasStructure = false) => labelPriority({ status, hasStructure })
    expect(p('operating', true)).toBeLessThan(p('operating'))
    expect(p('operating')).toBeLessThan(p('under construction'))
    expect(p('under construction')).toBeLessThan(p('planned'))
  })
})
