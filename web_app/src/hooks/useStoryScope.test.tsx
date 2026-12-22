import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))

import { prefetchStoryScope, useStoryScope } from './useStoryScope'

/** Whether the hook is settled on its first render, for a query cache filled (or not) beforehand. */
function settledWith(qc: QueryClient, st: string | undefined, city: string | null): boolean {
  let settled: boolean | null = null
  function Probe() {
    settled = useStoryScope('data-centers', 'data centers', st, city).settled
    return null
  }
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <Probe />
    </QueryClientProvider>,
  )
  return settled!
}

const FACTS = { meetings: 2, states: [{ state_code: 'FL', meetings: 58 }] }
const EMPTY_TOPO = { type: 'Topology', objects: { counties: { type: 'GeometryCollection', geometries: [] } }, arcs: [] }

describe('useStoryScope settled (#1564)', () => {
  it('is settled at once when the topic is idle (#3479)', () => {
    let settled: boolean | null = null
    function Probe() {
      settled = useStoryScope('data-centers', 'data centers', 'FL', 'Tallahassee', false).settled
      return null
    }
    renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <Probe />
      </QueryClientProvider>,
    )
    // No place asked fetches fire; a state with enabled=false is not waiting on caption facts.
    expect(settled).toBe(true)
  })

  it('is settled at once for the whole country', () => {
    expect(settledWith(new QueryClient(), undefined, null)).toBe(true)
  })

  it('a state waits for its caption facts', () => {
    expect(settledWith(new QueryClient(), 'FL', null)).toBe(false)
    const qc = new QueryClient()
    qc.setQueryData(['caption-facts', 'data-centers', 'FL', ''], FACTS)
    expect(settledWith(qc, 'FL', null)).toBe(true)
  })

  it('a city also waits for its county inputs (place coordinates and county shapes)', () => {
    const qc = new QueryClient()
    qc.setQueryData(['caption-facts', 'data-centers', 'FL', 'Tallahassee'], FACTS)
    expect(settledWith(qc, 'FL', 'Tallahassee')).toBe(false)
    qc.setQueryData(['story-scope', 'place-coords', 'FL'], { counts: { by_place: [] }, items: [] })
    qc.setQueryData(['us-atlas-counties-albers'], EMPTY_TOPO)
    expect(settledWith(qc, 'FL', 'Tallahassee')).toBe(true)
  })

  it('prefetchStoryScope warms exactly the queries a city waits on', () => {
    const qc = new QueryClient()
    const spy = vi.spyOn(qc, 'prefetchQuery').mockResolvedValue(undefined)
    prefetchStoryScope(qc, 'data-centers', 'FL', 'Tallahassee')
    expect(spy.mock.calls.map(([o]) => o.queryKey)).toEqual([
      ['caption-facts', 'data-centers', 'FL', 'Tallahassee'],
      ['us-atlas-counties-albers'],
      ['stance', 'chart', 'meeting-mentions', 'FL', 'Tallahassee'],
      ['story-scope', 'place-coords', 'FL'],
    ])
    spy.mockClear()
    prefetchStoryScope(qc, 'data-centers', 'FL', null)
    expect(spy.mock.calls.map(([o]) => o.queryKey)).toEqual([
      ['caption-facts', 'data-centers', 'FL', ''],
      ['us-atlas-counties-albers'],
      ['stance', 'chart', 'meeting-mentions', 'FL', ''],
    ])
  })
})
