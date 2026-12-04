import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { OFFICIALS_NOT_ON_RECORD, OfficialsGroup, PublicGroup } from './VoicesGroups'

// Test-only wording: nothing here is served by the app.
describe('Who spoke up groups (#1675)', () => {
  it('the officials group says their statements are not on record and prints no zero', () => {
    const html = renderToStaticMarkup(<OfficialsGroup />)
    expect(html).toContain('Officials')
    expect(html).toContain(OFFICIALS_NOT_ON_RECORD.replace("'", '&#x27;'))
    expect(html).toContain('not on record')
    expect(html.replace(/<[^>]*>/g, ' ')).not.toMatch(/\b0\b/)
  })
  it('keeps the served counts line it is given, above the not-on-record sentence', () => {
    const html = renderToStaticMarkup(
      <OfficialsGroup>
        <p>Officials: 7 against · 8 for (15 meetings)</p>
      </OfficialsGroup>,
    )
    expect(html.indexOf('7 against')).toBeLessThan(html.indexOf('not on record'))
  })
  it('the public group lists each quote as a speaker card, and is left out with no quotes', () => {
    expect(renderToStaticMarkup(<PublicGroup sides={[]} />)).toBe('')
    const html = renderToStaticMarkup(
      <PublicGroup
        sides={[{ title: 'Spoke for', side: 'for', items: [{ quote: 'quote-one', speakerName: 'Test P.', speakerRole: 'Resident', jurisdictionName: 'Testville, MO', meetingDate: '2026-05-07' }] }]}
      />,
    )
    expect(html).toContain('The public')
    expect(html).toContain('quote-one')
    expect(html).toContain('data-role="resident"')
    expect(html).toContain('data-side="for"')
  })
})
