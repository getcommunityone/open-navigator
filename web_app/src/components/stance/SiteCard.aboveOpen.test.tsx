import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SiteCard from './SiteCard'
import type { MapSite } from './siteMarkers'

const site = (hasStructure: boolean): MapSite =>
  ({ id: 's1', name: 'Test Site', status: 'operating', latitude: 39.0, longitude: -77.4, operator: 'Op', stateCode: 'VA', sourceName: null, license: null, hasStructure }) as MapSite

describe('SiteCard building popup (#2813, #2815)', () => {
  it('a site with a matched building offers "See the building"; one without, "See it from above" (#2815)', () => {
    expect(renderToStaticMarkup(<SiteCard sites={[site(true)]} />)).toContain('See the building')
    expect(renderToStaticMarkup(<SiteCard sites={[site(false)]} />)).toContain('See it from above')
  })
  it('the button opens a dialog, not an inline map', () => {
    expect(renderToStaticMarkup(<SiteCard sites={[site(true)]} />)).toContain('aria-haspopup="dialog"')
  })
})
