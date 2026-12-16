// #2960: HRSA health center locations on the Access to health care map.
import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import LayerSwitch from './LayerSwitch'
import HealthLayerFrame, { HEALTH_KEY } from './HealthLayerFrame'
import { HEALTH_COLOR } from './healthColor'
import { HEALTH_SLUG, LAYER_WORDS, ownLayer, parseLayer, resolveLayer } from './mapLayer'
import { healthCenterPopupHtml } from '../../lib/healthCenterPopup'

// The frame loads its map in the background. With no browser here, Leaflet fails after the test and turns the run red.
vi.mock('./HealthClusterMap', () => ({ default: () => null }))

const point = { resource_id: 'hrsa:BPS-1', name: 'Tres Puentes <b>', address: '271 E 138th St', city: 'Bronx', state_code: 'NY', zip: '10454', phone: '347-407-7120', website_url: 'https://example.org', lat: 40.8, lon: -73.9 }

describe('Health center layer (#2960)', () => {
  it('is the Access to health care story own layer, and no other topic gets it', () => {
    expect(HEALTH_SLUG).toBe('access-to-health-care')
    expect(parseLayer(new URLSearchParams('layer=health'))).toBe('health')
    expect(ownLayer('health', 'health')).toBe('health')
    expect(ownLayer('health', null)).toBeNull()
    expect(ownLayer('health', 'cameras')).toBeNull()
    expect(LAYER_WORDS.health).toBe('Health center locations')
  })

  it('Comments stays the default; the layer shows only when asked for', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasHealth: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: 'comments', hasSides: true, hasSites: false, hasHealth: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: 'health', hasSides: true, hasSites: false, hasHealth: true })).toEqual({ layer: 'health', fellBack: false })
  })

  it('the switch offers Health center locations beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="health" onLayer={() => {}} locations="health" />)
    expect(html).toContain('Health center locations')
    expect(html).toContain('Comments')
  })

  it('the popup shows name, address, phone and website, escaped, and leaves empty fields out', () => {
    const h = healthCenterPopupHtml(point)
    expect(h).toContain('Tres Puentes &lt;b&gt;')
    expect(h).toContain('271 E 138th St, Bronx, NY 10454')
    expect(h).toContain('tel:3474077120')
    expect(h).toContain('https://example.org')
    const bare = healthCenterPopupHtml({ ...point, phone: null, website_url: null, address: null, city: null, state_code: null, zip: null })
    expect(bare).not.toContain('tel:')
    expect(bare).not.toContain('Website')
  })

  it('the frame is titled, keyed with the map colour, and credits HRSA with a link to its source', () => {
    expect(HEALTH_KEY.every((k) => k.color === HEALTH_COLOR)).toBe(true)
    const html = renderToStaticMarkup(<HealthLayerFrame scopeLabel="Alabama" controls={null} />)
    expect(html).toContain('Health center locations · Alabama')
    expect(html).toContain('https://data.hrsa.gov/data/download')
    expect(html).toContain('HRSA Data Warehouse')
  })
})
