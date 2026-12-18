// #3978: venues, crashes, health centers and cameras draw on the same shape map as the data center sites.
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { POINT_LAYERS, groupZoom, pointLayerOf, pointMarks, pointStateBubbles, pointStateKey, streetFocus, type PointGroup, type PointLayer } from './pointLayers'
import { PointCredit, PointLine, PointMarks, PointStatus } from './PointLayer'
import { StateSiteBubbles, bubbleLabel } from './SiteMarks'
import type { MapLayer } from './mapLayer'
import { stateBubbleTitle } from './siteMarkers'

const ALL: PointLayer[] = ['venues', 'crashes', 'health', 'cameras']

const flat = (lon: number, lat: number): [number, number] => [lon, lat]
const group = (kind: string, lon: number, count: number, name: string | null = null): PointGroup => ({ kind, lat: 0, lon, count, name })
const idle = { isPending: false, isError: false, refetch: () => {} }

describe('Locations layers on the shape map (#3978)', () => {
  it('only the server-grouped layers are drawn this way', () => {
    for (const l of ALL) expect(pointLayerOf(l as MapLayer)).toBe(l)
    for (const l of ['comments', 'sites', 'rules'] as const) expect(pointLayerOf(l)).toBeNull()
    // #4220: the stations layer is a point layer of its topic's kind, and nothing without one.
    expect(pointLayerOf('stations', 'police')).toBe('police')
    expect(pointLayerOf('stations')).toBeNull()
  })

  it('marks of one kind that would overlap become one count; kinds never mix', () => {
    const marks = pointMarks('venues', [group('park', 0, 5), group('park', 1, 3), group('venue', 0.5, 2), group('park', 50, 1, 'Test Park')], flat, 1)
    expect(marks.map((m) => [m.kind, m.count])).toEqual([['park', 8], ['park', 1], ['venue', 2]])
    expect(marks[0]!.title).toBe('8 parks close together')
    expect(marks[1]!.title).toBe('Test Park · park')
    expect(marks[2]!.title).toBe('2 music venues, arenas and stadiums close together')
  })

  it('marks never cover each other, and a moved mark still opens its real spot', () => {
    const marks = pointMarks('venues', [group('park', 0, 500), group('venue', 0.5, 20)], flat, 1)
    const [a, b] = [marks[0]!, marks[1]!]
    expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(a.r + b.r)
    expect([a.lon, b.lon]).toEqual([0, 0.5])
  })

  it('a place the projection cannot draw is left out, not put somewhere else', () => {
    expect(pointMarks('crashes', [group('crash', 0, 4)], () => null, 1)).toEqual([])
  })

  it('the key names only the kinds drawn', () => {
    const parks = pointMarks('venues', [group('park', 0, 5)], flat, 1)
    expect(pointStateKey('venues', parks).map((k) => k.key)).toEqual(['park'])
    expect(pointStateKey('venues', [])).toEqual([])
  })

  it('a state circle is sized by its count and says the exact number on hover', () => {
    const b = pointStateBubbles([{ code: 'GA', n: 400, title: 'Georgia: 400 parks' }, { code: 'TX', n: 1600, title: 'Texas: 1,600 parks' }, { code: 'PR', n: 9, title: 'Puerto Rico' }, { code: 'AL', n: 0, title: 'Alabama' }], (c) => (c === 'PR' ? null : [1, 2]), 10)
    expect(b.map((x) => x.code)).toEqual(['TX', 'GA'])
    expect(b[0]!.r).toBeCloseTo(34)
    expect(b[1]!.r).toBeCloseTo(17)
    expect(stateBubbleTitle('Texas', b[0]!)).toBe('Texas: 1,600 parks')
    const html = renderToStaticMarkup(<svg><StateSiteBubbles bubbles={b} unit={10} nameOf={(c) => c} /></svg>)
    expect(html).toContain('1.6k')
    expect(html).toContain('Texas: 1,600 parks')
  })

  it('a circle holds a short number', () => {
    expect([7, 999, 1250, 9949, 9950, 18_766].map(bubbleLabel)).toEqual(['7', '999', '1.3k', '9.9k', '10k', '19k'])
  })

  it('one place opens on its street; a group opens further out', () => {
    expect(streetFocus({ lat: 1, lon: 2, count: 1 }, 8)).toEqual({ lat: 1, lon: 2, zoom: 15 })
    expect(streetFocus({ lat: 1, lon: 2, count: 30 }, 8).zoom).toBe(10)
  })

  it('a wider map asks the server for finer groups, within limits', () => {
    expect(groupZoom(0.1)).toBeGreaterThan(groupZoom(0.4))
    expect(groupZoom(0)).toBe(8)
    expect(groupZoom(1000)).toBe(6)
  })

  it('every mark can be reached and opened by keyboard, and says what it is', () => {
    const marks = pointMarks('crashes', [group('crash', 0, 1), group('crash', 50, 2023)], flat, 1)
    const html = renderToStaticMarkup(<svg><PointMarks layer="crashes" marks={marks} unit={1} onPick={() => {}} /></svg>)
    expect(html.match(/role="button"/g)).toHaveLength(2)
    expect(html).toContain('aria-label="Deadly crash"')
    expect(html).toContain('aria-label="2,023 deadly crashes close together"')
  })

  it('says when places are loading, missing, failed or not there, and nothing once they are drawn', () => {
    const status = (q: Partial<typeof idle> & { data?: { available: boolean } }, drawn = 0) => renderToStaticMarkup(<PointStatus layer="venues" query={{ ...idle, ...q }} scopeLabel="Georgia" drawn={drawn} />)
    expect(status({ isPending: true })).toContain('Loading venues and parks for Georgia')
    expect(status({ data: { available: false } })).toContain('Venues and parks are not available yet.')
    expect(status({ data: { available: true } })).toContain('No venues and parks are mapped in Georgia.')
    expect(status({ isError: true })).toContain('Try again')
    expect(status({ data: { available: true } }, 3)).toBe('')
  })

  it('every layer credits its source with a link, and shows no line until there are counts', () => {
    for (const l of ALL) {
      const credit = POINT_LAYERS[l].credit
      for (const c of Array.isArray(credit) ? credit : [credit]) expect(renderToStaticMarkup(<PointCredit layer={l} />)).toContain(`href="${c.href}"`)
      expect(renderToStaticMarkup(<PointLine layer={l} states={undefined} stateCode={null} />)).toBe('')
    }
  })
})
