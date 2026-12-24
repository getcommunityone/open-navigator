import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import WorkforceFundersList, { funderName, shortText } from './WorkforceFundersList'

const item = { grantor_ein: '000000001', grantor_name: 'FOUNDATION OF THE HILLS', total_amount: 12500, grant_count: 1, latest_tax_year: '2024', source_url: 'https://example.org/f.xml' }
const data = { as_of: '2026-12-01', first_tax_year: '2023', latest_tax_year: '2025', funder_count: 7, grant_count: 9, items: [item] }

describe('Who funds job and workforce nonprofits (#2838)', () => {
  it('names the state, the funder, the sum and a filing', () => {
    const h = renderToStaticMarkup(<WorkforceFundersList stateName="Alabama" data={data} />)
    expect(h).toContain('Who funds job and workforce nonprofits in Alabama')
    expect(h).toContain('Foundation of the Hills')
    expect(h).toContain('$12,500 in 1 grant')
    expect(h).toContain('href="https://example.org/f.xml"')
    expect(h).toContain('7 funders')
    expect(h).toContain('How this was calculated')
  })
  it('gives no ranking when there are too few', () => {
    const h = renderToStaticMarkup(<WorkforceFundersList stateName="Guam" data={{ ...data, funder_count: 2, grant_count: 3, items: [] }} />)
    expect(h).toContain('only 3 grants in Guam, too few to rank')
    expect(h).not.toContain('<li')
  })
  it('has empty, loading and error states', () => {
    expect(renderToStaticMarkup(<WorkforceFundersList stateName="Guam" data={{ funder_count: 0, grant_count: 0, items: [] }} />)).toContain('No funders on record')
    expect(renderToStaticMarkup(<WorkforceFundersList stateName="Guam" isLoading />)).toContain('Loading funders')
    expect(renderToStaticMarkup(<WorkforceFundersList stateName="Guam" isError />)).toContain('could not be loaded')
  })
  it('says how to apply, in the filing\'s words (#5230)', () => {
    const pf = { ...item, application_source_url: 'https://example.org/pf.xml', application_tax_year: '2024' }
    const show = (f: object) => renderToStaticMarkup(<WorkforceFundersList stateName="Alabama" data={{ ...data, items: [{ ...pf, ...f }] }} />)
    const open = show({ accepts_unsolicited: true, deadline_text: 'MARCH 1', restriction_text: 'OHIO ONLY' })
    expect(open).toContain('Accepts requests · Deadline: “MARCH 1”')
    expect(open).toContain('Restrictions: “OHIO ONLY”')
    expect(open).toContain('href="https://example.org/pf.xml"')
    expect(show({ accepts_unsolicited: true, deadline_text: 'No deadline' })).toContain('Accepts requests · No deadline')
    expect(show({ accepts_unsolicited: false })).toContain('Gives only to charities it chooses')
    expect(show({ accepts_unsolicited: null })).not.toContain('data-how-to-apply')
  })
  it('cuts a long text at a space', () => {
    expect(shortText('word '.repeat(50))).toMatch(/^(word )+word…$/)
    expect(shortText('Short')).toBe('Short')
  })
  it('leaves a mixed-case name alone', () => {
    expect(funderName('Tides Foundation')).toBe('Tides Foundation')
  })
})
