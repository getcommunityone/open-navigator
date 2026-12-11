import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { LegendItem } from '../chart/ChartFrame'
import type { TopicAreaReading } from '../../api/topics'
import { READING_WORDS } from '../home/readingKey'
import StoryCountyMap, { type PlaceCount } from './StoryCountyMap'

// #3014: the story county map's key names only colours its county fill draws. The legend the map hands its frame is caught here,
// and every row is checked against the fills of the drawn counties.
let caught: readonly LegendItem[] = []
vi.mock('../chart/ChartFrame', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../chart/ChartFrame')>()
  return {
    ...actual,
    default: ({ legend, children }: { legend: readonly LegendItem[] | ReactNode; children?: ReactNode }) => {
      if (Array.isArray(legend)) caught = legend as readonly LegendItem[]
      return <div data-chart-frame="">{children}</div>
    },
  }
})

// Test stand-ins: three square counties in Alabama (FIPS 01), side by side on the plane, as a TopoJSON with plain coordinates.
const square = (x: number): number[][] => [[x, 0], [x + 10, 0], [x + 10, 10], [x, 10], [x, 0]]
const TOPO = {
  type: 'Topology',
  arcs: [square(0), square(10), square(20)],
  objects: {
    counties: {
      type: 'GeometryCollection',
      geometries: [
        { type: 'Polygon', id: '01001', properties: { name: 'Autauga' }, arcs: [[0]] },
        { type: 'Polygon', id: '01003', properties: { name: 'Baldwin' }, arcs: [[1]] },
        { type: 'Polygon', id: '01005', properties: { name: 'Barbour' }, arcs: [[2]] },
      ],
    },
  },
}

const county = (geoid: string, meetings: number, extra: Partial<PlaceCount> = {}): PlaceCount => ({
  jurisdiction_id: `county_${geoid}`,
  jurisdiction_name: `County ${geoid}`,
  jurisdiction_type: 'county',
  geoid,
  meetings,
  ...extra,
})

const render = (props: Partial<Parameters<typeof StoryCountyMap>[0]> & { byPlace: PlaceCount[] }) => {
  caught = []
  const client = new QueryClient()
  client.setQueryData(['us-atlas-counties-albers'], TOPO)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StoryCountyMap stateCode="AL" scopeLabel="Alabama" onPickState={() => {}} subject="water fluoridation" {...props} />
    </QueryClientProvider>,
  )
  const counties = html.slice(html.indexOf('data-counties=""'))
  const fills = new Set([...counties.matchAll(/<path[^>]*data-group="(\d{5})"[^>]*fill="([^"]+)"/g)].map((m) => m[2]!))
  return { html, fills, legend: caught }
}

/** A legend row is drawn when a county carries its colour (a ramp row: any of its steps). Overlays and outlines are not fills. */
const drawn = (row: LegendItem, fills: ReadonlySet<string>) =>
  row.shape === 'ramp' ? (row.ramp ?? []).some((c) => fills.has(c)) : fills.has(row.color ?? '')

describe('the story county map key lists only the colours its counties draw (#3014)', () => {
  it('speaker mode: no "Lighter" row, and every row colour fills a county', () => {
    const { html, fills, legend } = render({
      byPlace: [
        county('01001', 12, { speakers_for: 2 }),
        county('01003', 9, { speakers_against: 1 }),
        county('01005', 4),
      ],
    })
    expect(fills.size).toBeGreaterThan(0)
    expect(legend.length).toBeGreaterThan(0)
    expect(legend.map((r) => r.key)).not.toContain('lighter')
    expect(html).not.toContain(READING_WORDS.lighter)
    for (const row of legend) expect(drawn(row, fills), `legend row "${row.label}" (${row.color})`).toBe(true)
  })

  it('reading mode: a thin county is drawn in full colour, so the key has no "Lighter" row either', () => {
    const area = (area_id: string, f: number, a: number): TopicAreaReading => ({
      area_level: 'county',
      area_id,
      axis: 'public',
      meetings_read: f + a,
      meetings_enough_evidence: f + a,
      for_meetings: f,
      against_meetings: a,
      split_meetings: 0,
      silent_meetings: 0,
      publishable: true,
    })
    const { html, fills, legend } = render({
      byPlace: [county('01001', 12), county('01003', 9), county('01005', 4)],
      // 01001 rests on 2 meetings, under the 5 a side needs before it is drawn in full colour elsewhere (#2141).
      positionReading: { side: 'public', compare: 'public', byCounty: [area('01001', 2, 0), area('01003', 0, 7)] },
    })
    expect(legend.map((r) => r.key)).not.toContain('lighter')
    expect(html).not.toContain(READING_WORDS.lighter)
    for (const row of legend) expect(drawn(row, fills), `legend row "${row.label}" (${row.color})`).toBe(true)
  })
})
