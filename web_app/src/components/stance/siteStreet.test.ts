import { describe, expect, it } from 'vitest'
import { CLUSTER_MIN, PIN_HIT, PIN_SIZE, OUTLINE_FILL, OUTLINE_STROKE, FOCUS_ZOOM, LABEL_ZOOM, OUTLINE_CAP, OUTLINE_ZOOM, sitePinHtml, labelsShown, outlineStyle, outlinesShown, outlinesToFetch } from './siteStreet'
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
  it('outlines are amber, not the site ink that blends into the base map, and never teal (#2813)', () => {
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
      expect(html).toContain(`d="${markPath(st.shape, PIN_SIZE / 2, PIN_SIZE / 2, PIN_SIZE / 2 - 2.5)}"`)
    }
  })
})

describe('street drill pins are big enough to see and hit (#2831)', () => {
  it('a 24 px diamond in a hit area of at least 32 px; numbered circles at least 36 px', () => {
    expect(PIN_SIZE).toBeGreaterThanOrEqual(24)
    expect(PIN_HIT).toBeGreaterThanOrEqual(32)
    expect(PIN_HIT).toBeGreaterThan(PIN_SIZE)
    expect(CLUSTER_MIN).toBeGreaterThanOrEqual(36)
    const html = sitePinHtml({ status: 'operating', hasStructure: false })
    expect(html).toContain(`width:${PIN_HIT}px;height:${PIN_HIT}px`)
    expect(html).toContain(`<svg width="${PIN_SIZE}" height="${PIN_SIZE}"`)
  })
})
