import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import StoryStatesMap, { type StateMarker, type StateStance } from './StoryStatesMap'

// Test-only geometry: matches ChartFrame.test.tsx. Never served by the app.
const square = (x0: number, y0: number, x1: number, y1: number) => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
]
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

function renderMap(byState: StateMarker[], stance: StateStance[]) {
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-states-albers'], topo)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <StoryStatesMap
          byState={byState}
          stance={stance}
          highlight={null}
          href={(c) => `/stories/data-centers?state=${c}`}
          subject="a data center"
        />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('StoryStatesMap filtered official-action rendering (#1603)', () => {
  it('renders cleanly when a state has official_action in byState but no stance row, and zeroes filtered-out states', () => {
    const byState: StateMarker[] = [
      // AL is ONLY in byState (no stance row) with filtered official_action_for_meetings=2.
      { state_code: 'AL', state: 'Alabama', meetings: 4, official_action_for_meetings: 2, official_action_against_meetings: 0 },
    ]
    const stance: StateStance[] = [
      // FL is absent from filtered byState, though unfiltered national stance had official_action_against_meetings=9.
      {
        state_code: 'FL',
        meetings: 5,
        speakers_for: 2,
        speakers_against: 1,
        speakers_question: 0,
        speakers_neutral: 0,
        official_action_for_meetings: 0,
        official_action_against_meetings: 9,
      },
    ]

    const html = renderMap(byState, stance)
    expect(html).toContain('No public comment: officials approved (meetings)')
    // Alabama row renders without throwing on missing speaker counts and shows its filtered count (2).
    const alRow = /<tr[^>]*>[\s\S]*?Alabama[\s\S]*?<\/tr>/.exec(html)?.[0] ?? ''
    expect(alRow).toContain('—')
    expect(alRow).toContain('>2</td>')
    // Florida row must NOT leak unfiltered national official_action_against_meetings=9.
    const flRow = /<tr[^>]*>[\s\S]*?Florida[\s\S]*?<\/tr>/.exec(html)?.[0] ?? ''
    expect(flRow).not.toContain('>9</td>')
  })

  it('hides official-action columns and leaks no unfiltered counts when filtered byState is empty', () => {
    const stance: StateStance[] = [
      {
        state_code: 'FL',
        meetings: 5,
        speakers_for: 2,
        speakers_against: 1,
        speakers_question: 0,
        speakers_neutral: 0,
        official_action_for_meetings: 4,
        official_action_against_meetings: 7,
      },
    ]

    const html = renderMap([], stance)
    expect(html).not.toContain('No public comment: officials approved (meetings)')
    expect(html).not.toContain('>7</td>')
  })
})
