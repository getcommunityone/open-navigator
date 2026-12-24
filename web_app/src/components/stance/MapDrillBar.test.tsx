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

  it('omits the duplicate United States map button when showBack is false and renders nothing without a county or story link (#5166)', () => {
    const h = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={['/?state=AL&city=Tuscaloosa']}>
          <MapDrillBar county stateCode="AL" onCountry={() => {}} storyHref={null} showBack={false} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(h).toBe('')
  })

  it('still renders the drill nav when showBack is false if a county is open in the URL (#4254, #5166)', () => {
    const h = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={['/?state=AL&city=Tuscaloosa&county=01125']}>
          <MapDrillBar county stateCode="AL" onCountry={() => {}} storyHref={null} showBack={false} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(h).toContain('data-map-drill="AL"')
    expect(h).not.toContain('United States map')
  })
})
