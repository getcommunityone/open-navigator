import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import MapDrillBar from './MapDrillBar'

describe('MapDrillBar (#2393)', () => {
  it('offers a clear button back to the country, and names the state shown', () => {
    const h = renderToStaticMarkup(
      <MemoryRouter>
        <MapDrillBar stateCode="WA" onCountry={() => {}} storyHref="/stories/data-centers?state=WA" />
      </MemoryRouter>,
    )
    expect(h).toMatch(/<button type="button" class="map-drill-back">.*Back to the United States map<\/button>/)
    expect(h).toContain('<strong aria-current="location">Washington</strong>')
    expect(h).toContain('Read Washington’s story')
  })
})
