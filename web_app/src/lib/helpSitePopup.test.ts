import { describe, expect, it } from 'vitest'
import type { MapSite } from '../components/stance/siteMarkers'
import { helpSiteAddress, helpSitePopupHtml, isHelpSite } from './helpSitePopup'

// Test stand-ins shaped like the points routes, not real places.
const site = (o: Partial<MapSite> = {}): MapSite => ({
  id: 'ajc:1', name: 'Test Career Center', status: 'job_center', latitude: 33.75, longitude: -84.37, operator: 'Affiliate American Job Center', sourceName: 'Test Labor Office', license: null,
  city: 'Testville', address: '1 Test Street, Testville, GA 30000', sourceUrl: 'https://source.example.test', phone: '404-555-0100', websiteUrl: 'https://center.example.test', ...o,
})

describe('a job center or shelter pin (its details on the street map)', () => {
  it('shows the kind, address, phone, website, directions and source', () => {
    const html = helpSitePopupHtml(site())
    for (const text of ['Test Career Center', 'Affiliate American Job Center', '1 Test Street, Testville, GA 30000', 'href="tel:4045550100"', 'https://center.example.test', 'Directions', 'Source: Test Labor Office']) expect(html).toContain(text)
    expect(html).not.toContain('30000, Testville')
  })

  it('leaves out what the source does not have', () => {
    const html = helpSitePopupHtml(site({ status: 'shelter', operator: null, address: null, city: null, phone: null, websiteUrl: null, sourceName: null, sourceUrl: null }))
    expect(html).toContain('Shelter')
    for (const text of ['tel:', 'Website', 'Source', 'null', 'undefined']) expect(html).not.toContain(text)
  })

  it('escapes the source text and drops a link that is not a web address', () => {
    const html = helpSitePopupHtml(site({ name: '<img src=x onerror=alert(1)>', websiteUrl: 'javascript:alert(1)' }))
    expect(html).not.toContain('<img')
    expect(html).not.toContain('javascript:')
  })

  it('credits the source\'s own wording, and OpenStreetMap where it placed the pin', () => {
    const shelter = helpSitePopupHtml(site({ status: 'shelter', sourceName: 'test_code', attribution: 'Data from Test Pantry (CC BY 4.0)' }))
    expect(shelter).toContain('href="https://source.example.test" target="_blank" rel="noopener noreferrer">Data from Test Pantry (CC BY 4.0)</a>')
    expect(shelter).not.toContain('test_code')
    expect(helpSitePopupHtml(site({ geocodeSource: 'nominatim' }))).toContain('OpenStreetMap contributors')
    expect(helpSitePopupHtml(site())).not.toContain('OpenStreetMap')
  })

  it('adds the city only where the address does not have it', () => {
    expect(helpSiteAddress({ address: '1 Test Street, Testville, GA 30000', city: 'Testville' })).toBe('1 Test Street, Testville, GA 30000')
    expect(helpSiteAddress({ address: '5 Testville Road', city: 'Testville' })).toBe('5 Testville Road, Testville')
    expect(helpSiteAddress({ address: null, city: 'Testville' })).toBe('Testville')
  })

  it('is for job centers and shelters, not data centers', () => {
    expect([isHelpSite({ status: 'job_center' }), isHelpSite({ status: 'shelter' }), isHelpSite({ status: 'operating' })]).toEqual([true, true, false])
  })
})
