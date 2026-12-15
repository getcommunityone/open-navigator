import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { WhereTheMoneyGoesTable } from './WhereTheMoneyGoes'
import type { LocalFinance } from '../api/localFinance'

// Test-only response: nothing here is served by the app.
const finance = (over: Partial<LocalFinance> = {}): LocalFinance => ({
  level: 'city',
  matched: true,
  jurisdiction_name: 'Sampleton',
  gov_type: 'city',
  state_code: 'ZZ',
  state: 'Samplestate',
  fiscal_year: '2023',
  population: null,
  total_taxes: null,
  property_tax: null,
  sales_tax: null,
  other_taxes: null,
  taxes_per_capita: null,
  total_expenditure: null,
  direct_expenditure: 2_000_000,
  categories: [
    { category: 'Parks', amount: 500_000, share_pct: 25 },
    { category: 'Police', amount: 1_500_000, share_pct: 75 },
  ],
  source: 'Test source',
  note: '',
  ...over,
})

describe('WhereTheMoneyGoesTable (#3470)', () => {
  it('lists every area by amount, largest first, with share, year and source', () => {
    const html = renderToStaticMarkup(<WhereTheMoneyGoesTable finance={finance()} />)
    expect(html).toContain('Where Sampleton&#x27;s money goes')
    expect(html.indexOf('Police')).toBeLessThan(html.indexOf('Parks'))
    expect(html).toContain('$1.5M')
    expect(html).toContain('$500K')
    expect(html).toContain('75%')
    expect(html).toContain('Fiscal year 2023')
    expect(html).toContain('$2.0M spent directly')
    expect(html).toContain('Source: Test source')
  })

  it('shows a dash for a missing share, never a made-up one', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable finance={finance({ categories: [{ category: 'Fire', amount: 900, share_pct: null }] })} />,
    )
    expect(html).toContain('$900')
    expect(html).toContain('—')
  })

  it('says so when there is no breakdown, with no empty rows', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable finance={finance({ categories: [], direct_expenditure: null })} />,
    )
    expect(html).toContain('No spending breakdown is available')
    expect(html).not.toContain('<table')
    expect(html).not.toContain('spent directly')
  })

  it('names the state and says the place has no figures of its own when the API fell back', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable
        finance={finance({ level: 'state', matched: false, jurisdiction_name: 'Samplestate' })}
        requestedLabel="Sampleton"
      />,
    )
    expect(html).toContain('Where Samplestate&#x27;s money goes')
    expect(html).toContain('We don&#x27;t have Sampleton&#x27;s own figures yet, so these are statewide.')
  })

  it('says which government it shows when a city falls back to its county', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable
        finance={finance({ level: 'county', matched: true, jurisdiction_name: 'Sample County' })}
        requestedLabel="Sampleton"
        requestedLevel="city"
      />,
    )
    expect(html).toContain('so these are for Sample County.')
  })

  it('adds no note when the government asked for is the one shown', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable finance={finance()} requestedLabel="Sampleton" requestedLevel="city" />,
    )
    expect(html).not.toContain('own figures yet')
  })

  it('rounds into the next unit instead of printing 1000.0M', () => {
    const html = renderToStaticMarkup(
      <WhereTheMoneyGoesTable finance={finance({ direct_expenditure: 999_960_000, categories: [] })} />,
    )
    expect(html).toContain('$1.0B spent directly')
  })
})
