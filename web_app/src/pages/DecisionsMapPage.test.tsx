// #5560: a private home on the decisions map. Test-only pins: nothing here is served.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import DecisionsMapPage from './DecisionsMapPage'

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  TileLayer: () => null,
  CircleMarker: ({ children, pathOptions }: { children: React.ReactNode; pathOptions: { dashArray?: string } }) => (
    <section data-dashed={String(!!pathOptions.dashArray)}>{children}</section>
  ),
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}))

const AREA = 'the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)'
const home = (id: string, theme: string) => ({
  event_decision_id: id, place_id: null, latitude: 30.5, longitude: -88.5, headline: `Variance ${id}`, primary_theme: theme,
  vote_tally: { yes: 5, no: 2 }, normalized_address: null, location_is_approximate: true, area_name: AREA,
})
const hall = {
  event_decision_id: 'c', place_id: 'hall', latitude: 31, longitude: -88, headline: 'Hall repairs', primary_theme: 'Transportation',
  vote_tally: { yes: null, no: null }, normalized_address: '1 Test Plaza, Testville, ZZ', location_is_approximate: false, area_name: null,
}

function html(pins: object[]) {
  const client = new QueryClient()
  client.setQueryData(['decisions-map', '', ''], pins)
  return renderToStaticMarkup(
    <MemoryRouter><QueryClientProvider client={client}><DecisionsMapPage /></QueryClientProvider></MemoryRouter>,
  )
}

describe('DecisionsMapPage', () => {
  it('draws homes that share a point as one dashed dot that lists every decision', () => {
    const out = html([home('a', 'Transportation'), hall, home('b', 'Social Protection')])
    expect(out.match(/<section/g)).toHaveLength(2)
    const [homes, exact] = out.split('<section').slice(1)
    expect(homes).toContain('data-dashed="true"')
    for (const said of ['2 decisions at this point', 'Variance a', 'Variance b']) expect(homes).toContain(said)
    expect(homes!.split(`Approximate location: a point inside ${AREA}`)).toHaveLength(3)
    expect(exact).toContain('data-dashed="false"')
    expect(exact).toContain('1 Test Plaza, Testville, ZZ')
    expect(homes).toContain('5–2 vote')
    expect(exact).not.toContain('Vote:')  // no count on record
    expect(out).toContain('3 mapped decisions in this view')
  })

  it('counts and lists a decision about two homes in one tract once', () => {
    const out = html([home('a', 'Transportation'), home('a', 'Transportation'), home('b', 'Transportation')])
    expect(out).toContain('2 decisions at this point')
    expect(out).toContain('2 mapped decisions in this view')
    expect(out.split('Variance a')).toHaveLength(2)
  })

  it('asks for every pin the API gives, so a dot lists all its decisions', async () => {
    const get = vi.spyOn(api, 'get').mockResolvedValue({ data: { pins: [] }, status: 200, statusText: 'OK' })
    const client = new QueryClient()
    renderToStaticMarkup(
      <MemoryRouter><QueryClientProvider client={client}><DecisionsMapPage /></QueryClientProvider></MemoryRouter>,
    )
    await client.getQueryCache().find({ queryKey: ['decisions-map', '', ''] })!.fetch()
    expect(get).toHaveBeenCalledWith('/decision/map', { params: { limit: '5000' } })
    get.mockRestore()
  })

  it('draws a point that also holds an exact place as an exact one', () => {
    const out = html([home('a', 'Transportation'), { ...hall, latitude: 30.5, longitude: -88.5 }])
    expect(out.match(/<section/g)).toHaveLength(1)
    expect(out).toContain('data-dashed="false"')
  })

  it('names the dashed outline and the mixed colour in the key only when they are drawn', () => {
    const drawn = html([home('a', 'Transportation'), home('b', 'Social Protection')])
    const plain = html([hall])
    for (const words of ['An address that may be a private home', 'More than one theme', 'The largest dots hold several decisions']) {
      expect(drawn).toContain(words)
      expect(plain).not.toContain(words)
    }
  })
})
