import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SiteCard from './SiteCard'
import type { MapSite } from './siteMarkers'

const site = (hasStructure: boolean): MapSite =>
  ({ id: 's1', name: 'Test Site', status: 'operating', latitude: 39.0, longitude: -77.4, operator: 'Op', stateCode: 'VA', sourceName: null, license: null, hasStructure }) as MapSite

describe('SiteCard aboveOpen (#2813)', () => {
  it('opens the view from above for a site with a matched building', () => {
    const html = renderToStaticMarkup(<SiteCard sites={[site(true)]} aboveOpen />)
    expect(html).toContain('Hide the view from above')
  })
  it('stays closed without a matched building, or without aboveOpen', () => {
    expect(renderToStaticMarkup(<SiteCard sites={[site(false)]} aboveOpen />)).toContain('See it from above')
    expect(renderToStaticMarkup(<SiteCard sites={[site(true)]} />)).toContain('See it from above')
  })
})
