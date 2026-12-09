import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import NonprofitGrantsList, { plainTitle } from './NonprofitGrantsList'

const item = (over = {}) => ({
  opportunity_id: '1', title: 'Reentry Employment Opportunities', agency_name: 'Department of Labor', close_date: '2027-01-15',
  external_url: 'https://www.grants.gov/search-results-detail/1', match_reason: 'agency' as const, ...over,
})

describe('Grants for nonprofits (#2835)', () => {
  it('lists title as a Grants.gov link with agency, deadline and the match evidence', () => {
    const h = renderToStaticMarkup(<NonprofitGrantsList data={{ as_of: '2026-12-09T18:00:00+00:00', items: [item(), item({ opportunity_id: '2', close_date: null, match_reason: 'keyword', external_url: null })] }} />)
    expect(h).toContain('href="https://www.grants.gov/search-results-detail/1"')
    expect(h).toContain('Reentry Employment Opportunities')
    expect(h).toContain('Due Jan 15, 2027')
    expect(h).toContain('No deadline listed')
    expect(h).toContain('data-match-reason="agency"')
    expect(h).toContain('Title is about workforce')
    expect(h).toContain('How this was calculated')
  })
  it('says so when nothing is open, with no rows', () => {
    const h = renderToStaticMarkup(<NonprofitGrantsList data={{ as_of: null, items: [] }} />)
    expect(h).toContain('No open grants right now')
    expect(h).not.toContain('<li')
  })
  it('has loading and error states', () => {
    expect(renderToStaticMarkup(<NonprofitGrantsList isLoading />)).toContain('Loading grants')
    expect(renderToStaticMarkup(<NonprofitGrantsList isError />)).toContain('could not be loaded')
  })
  it('shows entities in titles as text', () => {
    expect(plainTitle('Veterans&rsquo; Reintegration &amp; Work')).toBe('Veterans’ Reintegration & Work')
  })
})
