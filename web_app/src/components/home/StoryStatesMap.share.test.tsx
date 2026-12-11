import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import StoryStatesMap, { stateShareLine, type StateMarker } from './StoryStatesMap'
import { MEETINGS_NONE, NO_SIDE_RAMP, areaShare, shareLine } from './shapeMeasure'

// #3216: outside the reads, a state's meetings colour is the share of its recorded meetings, never the raw count.
// Test-only geometry: matches StoryStatesMap.officialAction.test.tsx (the test grid draws Alabama's squares). Never served by the app.
const square = (x0: number, y0: number, x1: number, y1: number) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
const topo = {
  type: 'Topology',
  arcs: [square(0, 0, 480, 600), square(490, 0, 970, 600)],
  objects: {
    states: {
      type: 'GeometryCollection',
      geometries: [
        { type: 'Polygon', id: '01', arcs: [[0]], properties: { name: 'Alabama' } },
        { type: 'Polygon', id: '12', arcs: [[1]], properties: { name: 'Florida' } },
      ],
    },
  },
}

function renderMap(byState: StateMarker[], highlight: string | null = null) {
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-states-albers'], topo)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <StoryStatesMap byState={byState} highlight={highlight} href={(c) => `/stories/data-centers?state=${c}`} subject="a data center" />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const fillsIn = (html: string) => new Set([...html.matchAll(/fill="(#[0-9a-fA-F]{3,8})"/g)].map((m) => m[1]!.toLowerCase()))

describe('StoryStatesMap share shading outside the reads (#3216)', () => {
  const above: StateMarker = { state_code: 'AL', state: 'Alabama', meetings: 30, recorded_meetings: 100 }
  const below: StateMarker = { state_code: 'AL', state: 'Alabama', meetings: 9, recorded_meetings: 12 }

  it('shades a state above the floor from the share ramp', () => {
    const fills = fillsIn(renderMap([above]))
    expect(NO_SIDE_RAMP.some((c) => fills.has(c.toLowerCase()))).toBe(true)
    expect(fills.has(MEETINGS_NONE.toLowerCase())).toBe(false)
  })

  it('leaves a state below the floor plain, whatever its raw count', () => {
    const fills = fillsIn(renderMap([below]))
    expect(fills.has(MEETINGS_NONE.toLowerCase())).toBe(true)
    expect(NO_SIDE_RAMP.some((c) => fills.has(c.toLowerCase()))).toBe(false)
  })

  it('keys the share, with a plain row and no "more meetings" wording', () => {
    const html = renderMap([above, { ...below, state_code: 'FL', state: 'Florida' }])
    expect(html).toContain('Share of meetings on a data center: lower → higher')
    expect(html).toContain('Too few meetings to compare')
    expect(html).not.toMatch(/darker = more meetings/)
  })

  it('gives the hover line from shareLine, counts and share, never a bare count', () => {
    const line = stateShareLine('Alabama', areaShare(30, 100), 'a data center')
    expect(line).toBe(`Alabama: ${shareLine(areaShare(30, 100), 'a data center')}`)
    expect(line).toContain('30 of 100 meetings we recorded')
    expect(stateShareLine('Florida', areaShare(9, 12), 'a data center')).toContain('too few recorded meetings')
  })

  it('keeps the count shade, and its key, when no recorded meetings are served', () => {
    const html = renderMap([{ state_code: 'AL', state: 'Alabama', meetings: 30 }, { state_code: 'FL', state: 'Florida', meetings: 9 }])
    expect(html).not.toContain('Share of meetings on')
  })
})
