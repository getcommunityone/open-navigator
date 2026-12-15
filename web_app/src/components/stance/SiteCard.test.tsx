import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SiteCard from './SiteCard'
import { toShelterSite, type MapSite } from './siteMarkers'

const site = (id: string): MapSite => ({ id, name: `Site ${id}`, status: 'operating', latitude: 34.7, longitude: -86.6, operator: 'Op', sourceName: 'Registry', license: null, city: 'Huntsville' })

// #2599: the card is an opaque card (white, border, shadow) wherever it opens, never see-through over the story's text.
describe('SiteCard', () => {
  it('renders as a solid card', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[site('a'), site('b')]} />)
    expect(h).toMatch(/class="[^"]*\bqcard--card\b/)
    expect(h).toContain('2 data center sites close together')
  })
})

describe('SiteCard for a shelter (#2675)', () => {
  const shelter = toShelterSite({ id: 'hsd-1', name: 'Hope House', latitude: 33.2, longitude: -87.3, state_code: 'AL', city: 'Tuscaloosa', address: '1 Main St', phone: '205-555-0100', website_url: 'https://hope.example', source: 'HomelessShelterDirectory.org', attribution: 'Listing from HomelessShelterDirectory.org', source_url: 'https://hsd.example/x' })
  it('shows name, place, phone, website, source with credit and directions', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[shelter]} />)
    expect(h).toContain('Hope House')
    expect(h).toContain('1 Main St, Tuscaloosa')
    expect(h).toContain('href="tel:2055550100"')
    expect(h).toContain('href="https://hope.example"')
    expect(h).toContain('Source: HomelessShelterDirectory.org')
    expect(h).toContain('Listing from HomelessShelterDirectory.org')
    expect(h).toContain('google.com/maps/dir')
    expect(h).not.toContain('data center')
  })
  it('leaves out what the source does not hold', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[toShelterSite({ id: 'x', name: 'Bare Shelter', latitude: 1, longitude: 2 })]} />)
    expect(h).toContain('Bare Shelter')
    expect(h).not.toContain('tel:')
    expect(h).not.toContain('Website')
  })
})

describe('SiteCard details (#2663)', () => {
  it('shows nothing extra when the record has no details', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[site('a')]} />)
    for (const k of ['data-site-capacity', 'data-site-approximate', 'data-site-sources', 'County', 'MW', 'Reported by']) expect(h).not.toContain(k)
  })
  it('shows what the record knows', () => {
    const s: MapSite = { ...site('a'), status: 'planned', county: 'King', statusAsOf: '2026-10-30', capacityMwPlanned: 120, sourceCount: 2, coordinatePrecision: 'approximate', sourceUrl: 'https://example.org/p' }
    const h = renderToStaticMarkup(<SiteCard sites={[s]} />)
    expect(h).toContain('planned as of 30 Oct 2026')
    expect(h).toContain('King County')
    expect(h).toContain('120 MW planned')
    expect(h).toContain('Location is approximate')
    expect(h).toMatch(/<a [^>]*href="https:\/\/example.org\/p"[^>]*>Reported by 2 sources<\/a>/)
  })
  it('shows a looked-up address as "Near ..." under the name, with its credit (#3482)', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[{ ...site('a'), address: 'Industrial Avenue, Janesville', addressApproximate: true, addressSource: 'nominatim_reverse' }]} />)
    expect(h).toContain('data-site-address="">Near Industrial Avenue, Janesville<')
    expect(h).toContain('© OpenStreetMap contributors')
    const own = renderToStaticMarkup(<SiteCard sites={[{ ...site('b'), address: '1 Data Way', addressApproximate: false, addressSource: 'source' }]} />)
    expect(own).toContain('data-site-address="">1 Data Way<')
    expect(own).not.toContain('data-address-credit')
  })
})
