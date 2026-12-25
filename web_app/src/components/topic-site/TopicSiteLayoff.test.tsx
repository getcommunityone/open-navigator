import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ClaimHelp } from './TopicSiteLayoff'

const row = { state_code: 'AL', state: 'Alabama', claim_url: 'https://example.gov/claim', claim_phone: '1-866-555-0100', info_url: null, source_url: 'https://example.gov', source_updated_at: '2026-10-01' }

describe('where to file for unemployment', () => {
  it('gives the state’s own site and phone, with the source and its date', () => {
    const html = renderToStaticMarkup(<ClaimHelp d={row} stateCode="AL" stateName="Alabama" />)
    expect(html).toContain('href="https://example.gov/claim"')
    expect(html).toContain('File in Alabama')
    expect(html).toContain('tel:')
    expect(html).toContain('updated Oct 1, 2026')
  })
  it('says so when we hold no link, and never guesses one', () => {
    const html = renderToStaticMarkup(<ClaimHelp d={null} stateCode="AL" stateName="Alabama" />)
    expect(html).toContain('We have no claim link for Alabama yet.')
    expect(html).toContain('?location=AL')
    expect(html).not.toContain('File in Alabama')
  })
})
