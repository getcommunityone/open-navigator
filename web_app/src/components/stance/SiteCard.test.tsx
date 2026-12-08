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
})
