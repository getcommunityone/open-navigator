import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import BusinessProgramsList, { safeHttpUrl } from './BusinessProgramsList'

const item = (over = {}) => ({
  program_id: 'sba-7a',
  name: '7(a) loan program',
  agency: 'Small Business Administration',
  level: 'federal' as const,
  description: 'SBA’s primary business loan program for providing financial assistance to small businesses.',
  website_url: 'https://www.sba.gov/funding-programs/loans/7a-loans',
  ...over,
})

describe('Help for businesses (#2836)', () => {
  it('lists state and federal programs with agency, level, description, safe links, and endorsement disclaimer', () => {
    const h = renderToStaticMarkup(
      <BusinessProgramsList
        stateName="Alabama"
        data={{
          as_of: '2026-12-24T12:00:00+00:00',
          items: [
            item({
              program_id: 'nist-mep-al',
              name: 'Alabama Technology Network',
              agency: 'NIST Manufacturing Extension Partnership',
              level: 'state' as const,
              description: 'Technical assistance center for manufacturers in Alabama.',
              website_url: 'https://www.atn.org/',
            }),
            item(),
          ],
        }}
      />,
    )
    expect(h).toContain('Help for businesses')
    expect(h).toContain('href="https://www.atn.org/"')
    expect(h).toContain('Alabama Technology Network')
    expect(h).toContain('data-program-level="state"')
    expect(h).toContain('Alabama center')
    expect(h).toContain('href="https://www.sba.gov/funding-programs/loans/7a-loans"')
    expect(h).toContain('Small Business Administration')
    expect(h).toContain('data-program-level="federal"')
    expect(h).toContain('Federal program')
    expect(h).toContain('primary business loan program')
    expect(h).toContain('How this was calculated')
    expect(h).toContain('A listing is not an endorsement.')
  })

  it('uses plain text instead of rendering unsafe URLs as links', () => {
    expect(safeHttpUrl('javascript:alert(1)')).toBeNull()
    expect(safeHttpUrl('data:text/html,<script>')).toBeNull()
    expect(safeHttpUrl('https://www.sba.gov/')).toBe('https://www.sba.gov/')
    const h = renderToStaticMarkup(
      <BusinessProgramsList
        data={{
          as_of: '2026-12-24T12:00:00+00:00',
          items: [item({ website_url: 'javascript:alert(1)' })],
        }}
      />,
    )
    expect(h).toContain('7(a) loan program')
    expect(h).not.toContain('href="javascript:')
  })

  it('shows empty state with no rows when none are returned', () => {
    const h = renderToStaticMarkup(<BusinessProgramsList data={{ as_of: null, items: [] }} />)
    expect(h).toContain('No business programs on record')
    expect(h).not.toContain('<li')
  })

  it('has loading and error states', () => {
    const loading = renderToStaticMarkup(<BusinessProgramsList isLoading />)
    expect(loading).toContain('Loading business programs')
    expect(loading).toContain('aria-busy="true"')
    expect(renderToStaticMarkup(<BusinessProgramsList isError />)).toContain('could not be loaded')
  })
})
