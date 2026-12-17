import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import MapCountyOpen, { countyNameIn } from './MapCountyOpen'

const TOPO = { objects: { counties: { geometries: [{ id: '01125', properties: { name: 'Tuscaloosa' } }, { id: '22071', properties: { name: 'Orleans Parish' } }] } } }

function render(search: string, stateCode = 'AL') {
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-counties-albers'], TOPO)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/?${search}`]}>
        <MapCountyOpen stateCode={stateCode} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('MapCountyOpen (#4254)', () => {
  it('names the county the address opens, with the way back to the state', () => {
    const html = render('county=01125')
    expect(html).toContain('Tuscaloosa County')
    expect(html).toContain('Show all of Alabama')
  })

  it('names nothing for no county, an unknown one, or another state’s', () => {
    expect(render('')).toBe('')
    expect(render('county=01999')).toBe('')
    expect(render('county=22071')).toBe('')
  })

  it('keeps the local word for a county', () => {
    expect(countyNameIn(TOPO, '22071')).toBe('Orleans Parish')
  })
})
