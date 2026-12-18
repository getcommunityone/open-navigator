// #2960: HRSA health center locations on the Access to health care map.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import LayerSwitch from './LayerSwitch'
import { HEALTH_SLUG, LAYER_WORDS, ownLayer, parseLayer, resolveLayer } from './mapLayer'
import { areaKey } from './areaKey'
import { EMERGENCY_LINE, edPeriod, healthCenterPopupHtml } from '../../lib/healthCenterPopup'
import { careCounts, pointStateKey } from './pointLayers'
import { HEALTH_COLOR, HOSPITAL_COLOR } from './healthColor'
import { HOUSE_THEME } from '../../utils/houseTheme'
import type { HealthCenterPoint } from '../../api/healthCenters'

const point: HealthCenterPoint = { resource_id: 'hrsa:BPS-1', name: 'Tres Puentes <b>', address: '271 E 138th St', city: 'Bronx', state_code: 'NY', zip: '10454', phone: '347-407-7120', website_url: 'https://example.org', lat: 40.8, lon: -73.9 }

describe('Health center layer (#2960)', () => {
  it('is the Access to health care story own layer, and no other topic gets it', () => {
    expect(HEALTH_SLUG).toBe('access-to-health-care')
    expect(parseLayer(new URLSearchParams('layer=health'))).toBe('health')
    expect(ownLayer('health', 'health')).toBe('health')
    expect(ownLayer('health', null)).toBeNull()
    expect(ownLayer('health', 'cameras')).toBeNull()
    expect(LAYER_WORDS.health).toBe('Care locations') // #3128; the URL stays ?layer=health
  })

  it('Comments stays the default; the layer shows only when asked for', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasHealth: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: 'comments', hasSides: true, hasSites: false, hasHealth: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: 'health', hasSides: true, hasSites: false, hasHealth: true })).toEqual({ layer: 'health', fellBack: false })
  })

  it('the switch offers Care locations beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="health" onLayer={() => {}} locations="health" />)
    expect(html).toContain('Care locations')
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

  // #3808: national shaded shapes use HOUSE_THEME.neutral (via AreaBasemap / areaKey), not a hardcoded fill.
  it('the national shape key is first and matches the theme neutral the map draws', () => {
    const national = areaKey(null)
    expect(national).toMatchObject({ key: 'area-state', label: 'State', color: HOUSE_THEME.neutral, shape: 'square' })
    expect(areaKey('AL').key).toBe('area-county')
    const mapSrc = readFileSync(new URL('./HealthClusterMap.tsx', import.meta.url), 'utf8')
    expect(mapSrc).toContain('<AreaBasemap')
    expect(mapSrc).not.toMatch(/STATE_SHAPES_FILL\s*=\s*['\"]#D3D9DB['\"]/)
    const baseSrc = readFileSync(new URL('./AreaBasemap.tsx', import.meta.url), 'utf8')
    expect(baseSrc).toContain('HOUSE_THEME.neutral')
  })

  // #3128, #3136: hospitals beside health centers; a hospital's CMS emergency room figure with its period and the 911 line.
  it('a popup names its kind', () => {
    expect(healthCenterPopupHtml(point)).toContain('Health center')
    expect(healthCenterPopupHtml({ ...point, kind: 'hospital' })).toContain('Hospital')
  })

  it('a hospital with a CMS figure shows it with its period, the 911 line, what it measures and the source', () => {
    const h = healthCenterPopupHtml({ ...point, kind: 'hospital', ed_median_minutes: 162, ed_period_start: '2025-01-01', ed_period_end: '2025-12-31' })
    expect(h).toContain('Typical ER visit: 162 minutes (median, Jan–Dec 2025)')
    expect(h).toContain(EMERGENCY_LINE)
    expect(h.indexOf('call 911')).toBeLessThan(h.indexOf('Typical ER visit'))
    expect(h).toContain('not a live wait')
    expect(h).toContain('CMS Care Compare')
    expect(h).not.toMatch(/live wait time|current wait/i)
  })

  it('a hospital without a figure, a zero, or a missing period says nothing about the ER', () => {
    for (const extra of [{}, { ed_median_minutes: null }, { ed_median_minutes: 0, ed_period_start: '2025-01-01', ed_period_end: '2025-12-31' }, { ed_median_minutes: 90, ed_period_start: null, ed_period_end: '2025-12-31' }]) {
      const h = healthCenterPopupHtml({ ...point, kind: 'hospital', ...extra })
      expect(h).not.toContain('ER visit')
      expect(h).not.toContain('911')
    }
    expect(healthCenterPopupHtml({ ...point, ed_median_minutes: 90, ed_period_start: '2025-01-01', ed_period_end: '2025-12-31' })).not.toContain('ER visit')
  })

  it('a period across two years names both', () => {
    expect(edPeriod('2024-07-01', '2025-06-30')).toBe('Jul 2024–Jun 2025')
    expect(edPeriod('bad', '2025-06-30')).toBeNull()
  })

  it('the layer counts both kinds, leaving out a kind with none', () => {
    expect(careCounts(217, 131)).toBe('217 health centers and 131 hospitals')
    expect(careCounts(1, 0)).toBe('1 health center')
    expect(careCounts(0, 2)).toBe('2 hospitals')
    expect(careCounts(0, 0)).toBe('')
  })

  it('the key names hospitals only when a hospital is drawn, in its own colour and shape', () => {
    const mark = (kind: string) => ({ key: kind, kind, x: 0, y: 0, r: 1, lat: 0, lon: 0, count: 1, title: kind })
    expect(pointStateKey('health', [mark('center')]).map((k) => k.key)).toEqual(['health-center'])
    const both = pointStateKey('health', [mark('center'), mark('hospital')])
    expect(both.map((k) => k.key)).toEqual(['health-center', 'hospital'])
    expect(both[1]).toMatchObject({ color: HOSPITAL_COLOR, shape: 'square' })
    expect(HOSPITAL_COLOR).not.toBe(HEALTH_COLOR)
  })
})
