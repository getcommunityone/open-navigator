import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { OfficeContactLine } from './OfficialActions'

// Test fixtures, not real contacts.
const contact = { phone: '205-555-0199', email: 'cityhall@example.gov', source_url: 'https://league.example/al' }

describe('OfficeContactLine (#2481)', () => {
  it('offers to call and email city hall, with the source', () => {
    const html = renderToStaticMarkup(<OfficeContactLine contact={contact} city="Tuscaloosa" />)
    expect(html).toContain('href="tel:2055550199"')
    expect(html).toContain('Call Tuscaloosa city hall: 205-555-0199')
    expect(html).toContain('href="mailto:cityhall@example.gov"')
    expect(html).toContain('href="https://league.example/al"')
  })

  it('shows only what is on record', () => {
    const html = renderToStaticMarkup(
      <OfficeContactLine contact={{ phone: null, email: 'cityhall@example.gov', source_url: null }} city="Tuscaloosa" />,
    )
    expect(html).not.toContain('tel:')
    expect(html).not.toContain('source')
    expect(html).toContain('Email Tuscaloosa city hall')
  })

  it('renders nothing when there is no contact, never a stand-in number', () => {
    expect(renderToStaticMarkup(<OfficeContactLine contact={null} city="Tuscaloosa" />)).toBe('')
    expect(
      renderToStaticMarkup(<OfficeContactLine contact={{ phone: ' ', email: null, source_url: 'x' }} city="Tuscaloosa" />),
    ).toBe('')
  })
})
