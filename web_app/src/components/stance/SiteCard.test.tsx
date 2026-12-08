import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SiteCard from './SiteCard'
import type { MapSite } from './siteMarkers'

const site = (id: string): MapSite => ({ id, name: `Site ${id}`, status: 'operating', latitude: 34.7, longitude: -86.6, operator: 'Op', sourceName: 'Registry', license: null, city: 'Huntsville' })

// #2599: the card is an opaque card (white, border, shadow) wherever it opens, never see-through over the story's text.
describe('SiteCard', () => {
  it('renders as a solid card', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[site('a'), site('b')]} />)
    expect(h).toMatch(/class="[^"]*\bqcard--card\b/)
    expect(h).toContain('2 data center sites close together')
  })
})
