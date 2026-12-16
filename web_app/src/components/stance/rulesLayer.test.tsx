// #3102: where a place's own ordinance allows short-term rentals, as the map's second layer.
import { describe, expect, it } from 'vitest'
import type { ReactElement } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup as render } from 'react-dom/server'
import type { RuleArea, RulePlace } from '../../api/rentalRules'
import { ruleAreaPopupHtml } from '../../lib/ruleAreaPopup'
import LayerSwitch from './LayerSwitch'
import RulesLayerFrame, { ruleKey, rulesBasis, rulesTitle } from './RulesLayerFrame'
import { LAYER_WORDS, RENTALS_SLUG, ownLayer, parseLayer, resolveLayer } from './mapLayer'
import { RULE_COLORS, ruleColor } from './ruleColors'

// The frame's "Ask the city" reads the API (#4059), so it needs a query client.
const renderToStaticMarkup = (el: ReactElement) => render(<QueryClientProvider client={new QueryClient()}>{el}</QueryClientProvider>)

const square = { type: 'Polygon', coordinates: [[[0, 0], [0, 1], [1, 1], [0, 0]]] }
const area = (o: Partial<RuleArea>): RuleArea => ({
  place_law_area_id: 'x', area_kind: 'historic_district', area_label: 'Historic districts', area_name: 'Test Row', rule_type: 'special_exception_only',
  rule_label: 'Needs zoning board approval', palette_key: 'limited', rule_text: 'Every home needs approval.', limit_text: null, section_cite: 'Sec. 1(a)',
  law_url: 'https://example.org/code.pdf', law_effective_on: '2025-01-01', checked_on: '2026-12-15', geometry: square, ...o,
})
const place = (areas: RuleArea[]): RulePlace => ({ jurisdiction_id: 'p1', jurisdiction_name: 'Testville', state_code: 'AL', boundary_map_url: 'https://example.org/map', boundary_read_on: '2026-12-15', areas })
const full = place([
  area({ place_law_area_id: 'a' }),
  area({ place_law_area_id: 'b', area_name: 'Other Row' }),
  area({ place_law_area_id: 'c', area_kind: 'tourist_overlay', area_label: 'Downtown', area_name: null, rule_type: 'allowed_up_to_days', rule_label: 'Allowed for limited days a year', palette_key: 'permit' }),
  area({ place_law_area_id: 'd', area_kind: 'everywhere', area_label: 'Anywhere in the city', area_name: null, rule_type: 'banned', rule_label: 'Banned', palette_key: 'strict', rule_text: 'No garage apartments.', geometry: null }),
])

describe('rental rules layer (#3102)', () => {
  it('belongs to the short-term rentals topic only', () => {
    expect(RENTALS_SLUG).toBe('short-term-rentals')
    expect(parseLayer(new URLSearchParams('layer=rules'))).toBe('rules')
    expect(ownLayer('rules', 'rules')).toBe('rules')
    expect(ownLayer('rules', null)).toBeNull()
    expect(ownLayer('rules', 'health')).toBeNull()
  })

  it('shows only when asked for and only where a law has been read', () => {
    expect(resolveLayer({ requested: null, hasSides: true, hasSites: false, hasRules: true }).layer).toBe('comments')
    expect(resolveLayer({ requested: 'rules', hasSides: true, hasSites: false, hasRules: true })).toEqual({ layer: 'rules', fellBack: false })
    expect(resolveLayer({ requested: 'rules', hasSides: true, hasSites: false, hasRules: false }).layer).toBe('comments')
  })

  it('the switch offers it beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="comments" onLayer={() => {}} locations="rules" />)
    expect(html).toContain(LAYER_WORDS.rules)
    expect(html).toContain('Comments')
  })

  it('the key has one row per kind of area drawn, in the map colours', () => {
    const key = ruleKey([full])
    expect(key.map((k) => k.label)).toEqual(['Historic districts: needs zoning board approval', 'Downtown: allowed for limited days a year'])
    expect(key.map((k) => k.color)).toEqual([RULE_COLORS.limited, RULE_COLORS.permit])
    expect(ruleColor('not-a-role')).toBe(RULE_COLORS.unknown)
  })

  it('the title claims a strictest area only when the areas differ', () => {
    expect(rulesTitle([full])).toBe('In Testville, short-term rental rules are strictest in the historic districts')
    expect(rulesTitle([place([area({})])])).toBe('Where short-term rentals are allowed in Testville')
    const tie = [area({}), area({ area_kind: 'tourist_overlay', area_label: 'Downtown', rule_type: 'capped', palette_key: 'limited' })]
    expect(rulesTitle([place(tie)])).toBe('Where short-term rentals are allowed in Testville')
  })

  it('an area with no shape is never shown as a rule for the whole place', () => {
    const html = renderToStaticMarkup(<RulesLayerFrame places={[place([area({}), area({ place_law_area_id: 'z', area_kind: 'rest_of_city', rule_text: 'Lost its shape.', geometry: null })])]} scopeLabel="Alabama" controls={null} />)
    expect(html).not.toContain('Lost its shape.')
  })

  it('says which version was read and that later changes may be missing', () => {
    expect(rulesBasis(full)).toContain('January 1, 2025')
    expect(rulesBasis(full)).toContain('Changes since that version may not be shown')
    // What one town's law says belongs in its rows, never in words every town shares.
    expect(rulesBasis(full)).not.toContain('license')
  })

  it('the frame names what is banned everywhere and links its sources', () => {
    const html = renderToStaticMarkup(<RulesLayerFrame places={[full]} scopeLabel="Alabama" controls={null} />)
    expect(html).toContain('Everywhere in Testville')
    expect(html).toContain('No garage apartments.')
    expect(html).toContain('https://example.org/code.pdf')
    expect(html).toContain('https://example.org/map')
  })

  it('a cap shows on its area, and a missing count is said, never filled from the whole place (#4050)', () => {
    const capped = area({ area_kind: 'tourist_overlay', area_label: 'Downtown', area_name: null, palette_key: 'permit', rule_label: 'Allowed', license_cap: 150, license_cap_scope: 'homes in larger buildings' })
    const town: RulePlace = { ...place([capped]), license_count: 429, license_count_what: 'active rentals', license_count_on: '2026-11-17', license_count_url: 'https://example.org/meeting' }
    expect(ruleKey([town])[0].label).toBe('Downtown: allowed, 150-license cap')
    const popup = ruleAreaPopupHtml(capped)
    expect(popup).toContain('License cap: 150')
    expect(popup).toContain('We haven’t found a published count')
    expect(popup).not.toContain('In use now')
    const html = renderToStaticMarkup(<RulesLayerFrame places={[town]} scopeLabel="Alabama" controls={null} />)
    expect(html).toContain('429 active rentals')
    expect(html).toContain('Nov 17, 2026')
    expect(html).toContain('https://example.org/meeting')
    expect(html).toContain('That isn’t a count against a license cap')
    const counted = { ...capped, license_count: 1120, license_count_on: '2026-12-01', license_count_url: 'https://example.org/count' }
    expect(ruleAreaPopupHtml(counted)).toContain('1,120 (Dec 1, 2026)')
    expect(renderToStaticMarkup(<RulesLayerFrame places={[{ ...town, areas: [counted] }]} scopeLabel="Alabama" controls={null} />)).not.toContain('against a license cap')
  })

  it('no cap and no count add nothing', () => {
    expect(ruleAreaPopupHtml(area({}))).not.toContain('cap')
    expect(renderToStaticMarkup(<RulesLayerFrame places={[full]} scopeLabel="Alabama" controls={null} />)).not.toContain('data-license-count')
  })

  it('the popup names the area and its section, escaped', () => {
    const h = ruleAreaPopupHtml(area({ area_name: 'A <b>', limit_text: 'At most 5.' }))
    expect(h).toContain('A &lt;b&gt; historic district')
    expect(h).toContain('At most 5.')
    expect(ruleAreaPopupHtml(area({ area_kind: 'tourist_overlay', area_name: 'Riverfront' }))).not.toContain('historic district')
    expect(h).toContain('Sec. 1(a)')
    expect(ruleAreaPopupHtml(area({ law_url: 'javascript:alert(1)' }))).not.toContain('<a ')
  })
})
