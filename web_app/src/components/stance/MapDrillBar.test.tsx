import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import MapDrillBar from './MapDrillBar'

describe('MapDrillBar (#2393, #5166)', () => {
  it('offers a clear button back to the country, and no longer repeats the state (#2493)', () => {
    const h = renderToStaticMarkup(
      <MemoryRouter>
        <MapDrillBar stateCode="WA" onCountry={() => {}} storyHref="/stories/data-centers?state=WA" />
      </MemoryRouter>,
    )
    expect(h).toMatch(/<button type="button" class="map-drill-back">.*United States map<\/button>/)
    expect(h).not.toContain('<strong aria-current="location">')
    expect(h).toContain('Read Washington’s story')
  })

  it('keeps the way back to the U.S. map on a place-scoped Home, with no story link (#5205)', () => {
    const h = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={['/?state=AL&city=Tuscaloosa']}>
          <MapDrillBar county stateCode="AL" onCountry={() => {}} storyHref={null} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(h).toContain('United States map</button>')
  })
})
