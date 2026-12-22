import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { ReactElement } from 'react'
import StoryStatesMap, { type StateMarker } from './StoryStatesMap'
import TerritoryPills, { MAP_PILL_CODES, pillAction, swatchBackground } from './TerritoryPills'
import { NOT_CHECKED } from './readingKey'
import { STATE_CODES, TERRITORY_CODES, TERRITORY_NAMES } from '../../lib/usStates'

// #1137: DC and the territories as pills under the story box maps.
// Test-only geometry (as in StoryStatesMap.share.test.tsx): two square "states". Never served by the app.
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

function renderMap(byState: StateMarker[], extra: Partial<Parameters<typeof StoryStatesMap>[0]> = {}) {
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-states-albers'], topo)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <StoryStatesMap byState={byState} href={(c) => `/stories/data-centers?state=${c}`} subject="a data center" {...extra} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const pillHtml = (html: string, code: string) => html.match(new RegExp(`<(?:button|span)[^>]*data-pill="${code}"[^>]*>.*?</(?:button|span)>`))?.[0] ?? ''

describe('territory codes (#1137)', () => {
  it('lists the five territories, with names, and keeps them out of the state launch list', () => {
    expect(TERRITORY_CODES).toEqual(['PR', 'GU', 'VI', 'AS', 'MP'])
    for (const c of TERRITORY_CODES) {
      expect(TERRITORY_NAMES[c]).toBeTruthy()
      expect(STATE_CODES).not.toContain(c)
    }
    expect(MAP_PILL_CODES).toEqual(['DC', 'PR', 'GU', 'VI', 'AS', 'MP'])
  })
})

describe('pill colour and the 0-meeting state (#1137)', () => {
  const al: StateMarker = { state_code: 'AL', state: 'Alabama', meetings: 30 }
  const pr: StateMarker = { state_code: 'PR', state: 'Puerto Rico', meetings: 30 }

  it('draws a pill for DC and each territory', () => {
    const html = renderMap([al, pr])
    for (const code of MAP_PILL_CODES) expect(html).toContain(`data-pill="${code}"`)
  })

  it('colours a pill with meetings the way a box with the same counts is coloured', () => {
    const html = renderMap([al, pr])
    const prPill = pillHtml(html, 'PR')
    expect(prPill).toContain('<button')
    const fill = prPill.match(/data-pill-fill="([^"]+)"/)?.[1]
    expect(fill).toBeTruthy()
    // Alabama, with the same count, has boxes in that same colour.
    expect(html).toMatch(new RegExp(`data-state="AL"[^>]*fill="${fill}"`))
    expect(prPill).toContain('aria-label="PR, Puerto Rico: 30 meetings"')
  })

  it('shows a place with no meetings muted, "0 meetings", not clickable and with no colour', () => {
    const html = renderMap([al, pr])
    const gu = pillHtml(html, 'GU')
    expect(gu).toContain('data-pill-empty')
    expect(gu).toContain('aria-disabled="true"')
    expect(gu).toContain('0 meetings')
    expect(gu).not.toContain('<button')
    expect(gu).not.toContain('data-pill-fill')
    expect(gu).toContain('role="img"')
    expect(gu).not.toContain('sr-only') // "0 meetings" is visible on a phone too
    expect(html).toContain('class="max-md:hidden"') // #4780: 0-meeting territory chips stay hidden on mobile
  })

  it('uses totalMeetings for the title and explains unplaced meetings in the caption (#4780)', () => {
    const html = renderMap([al, pr], { totalMeetings: 100 })
    expect(html).toContain('Records nationwide mention data centers in 100 meetings')
    expect(html).toContain('60 placed in a state; 40 meetings are not placed in a state')
  })

  it('shows a map skeleton overlay while the national grid is still building (#4780)', () => {
    const html = renderMap([al, pr])
    if (html.includes('data-national-grid="building"')) {
      expect(html).toContain('data-testid="national-grid-skeleton"')
    }
  })

  it('paints the "not checked yet" hatch as a CSS stripe, never a blank swatch', () => {
    expect(swatchBackground(NOT_CHECKED.fill)).toContain('repeating-linear-gradient')
    expect(swatchBackground(NOT_CHECKED.fill)).toContain(NOT_CHECKED.stripe)
    expect(swatchBackground('#0f766e')).toBe('#0f766e')
    const html = renderToStaticMarkup(<TerritoryPills pills={[{ code: 'PR', name: 'Puerto Rico', meetings: 2, fill: NOT_CHECKED.fill }]} onPick={() => {}} />)
    expect(html).toContain('repeating-linear-gradient')
    expect(html).not.toContain('background:url(#')
  })

  it('can be turned off', () => {
    expect(renderMap([al, pr], { territories: false })).not.toContain('data-territory-pills')
  })

  it('a territory story says it has no map of its own', () => {
    const html = renderMap([al, pr], { zoom: { stateCode: 'PR' }, highlight: 'PR' })
    expect(html).toContain('data-no-territory-map')
    expect(html).toContain('No map of Puerto Rico is available yet')
    expect(html).toContain('Puerto Rico: 30 meetings on record')
  })
})

describe('pill navigation (#1137)', () => {
  it('opens the story for a territory with meetings, does what a box does for DC, and nothing at 0', () => {
    expect(pillAction(3, false, false)).toBe('story')
    expect(pillAction(3, true, false)).toBe('box')
    expect(pillAction(0, false, false)).toBe('none')
    expect(pillAction(0, true, false)).toBe('none')
    expect(pillAction(3, false, true)).toBe('none')
  })

  it('one click (or tap) on a pill hands its code to onPick', () => {
    const onPick = vi.fn()
    const tree = TerritoryPills({ pills: [{ code: 'PR', name: 'Puerto Rico', meetings: 2, fill: '#999999' }], onPick }) as ReactElement<{ children: ReactElement[] }>
    const li = tree.props.children[0] as ReactElement<{ children: ReactElement<{ onClick: () => void }> }>
    li.props.children.props.onClick()
    expect(onPick).toHaveBeenCalledWith('PR')
  })
})
