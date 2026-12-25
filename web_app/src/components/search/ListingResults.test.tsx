import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import ListingResults, { type Listing } from './ListingResults'

const draw = (kind: 'public_help' | 'events', results: Listing[]) =>
  renderToStaticMarkup(<MemoryRouter><ListingResults kind={kind} results={results} /></MemoryRouter>)

const shelter: Listing = {
  title: 'Sample House',
  subtitle: 'Testville, AL',
  description: 'Sample House. <mark>shelter</mark>, women',
  metadata: { resource_id: 'r1', phone: '555-0100', location_withheld: true, address: '99 Secret Rd', source_url: 'https://example.org', attribution: 'Sample directory', jurisdiction_id: 't1' },
}
const market: Listing = {
  title: 'Sample Market',
  subtitle: 'City of Testville',
  description: 'Sample Market',
  metadata: { local_event_id: 'e1', date: '2027-01-09', start_time: '09:00', location: 'Town Square', source_url: 'https://example.gov', ticket_url: null, jurisdiction: 'Testville', jurisdiction_id: 't1' },
}

describe('Public help and Events results (#5252)', () => {
  it('never shows an address a shelter keeps private, even if one arrives', () => {
    const html = draw('public_help', [shelter])
    expect(html).not.toContain('Secret')
    expect(html).toContain('keeps its location private')
    expect(html).toContain('href="tel:5550100"')
  })

  it('shows a public address, the matched words and the source', () => {
    const html = draw('public_help', [{ ...shelter, metadata: { ...shelter.metadata, location_withheld: false, address: '1 Main St' } }])
    expect(html).toContain('1 Main St')
    expect(html).toMatch(/<mark[^>]*>shelter<\/mark>/)
    expect(html).toContain('Sample directory')
  })

  it("shows an event's own day and time, and a title that is not a link", () => {
    const html = draw('events', [market])
    expect(html).toContain('Sat, Jan 9, 2027')
    expect(html).toContain('9:00 AM')
    expect(html).toContain('>Sample Market</h3>')
    expect(html).toContain('View the event listing')
    expect(html).toContain('/jurisdiction/t1/events')
    expect(html).not.toContain('View tickets')
  })

  it('drops a link that is not a web address', () => {
    expect(draw('events', [{ ...market, metadata: { ...market.metadata, source_url: 'javascript:alert(1)' } }])).not.toContain('javascript:')
  })
})
