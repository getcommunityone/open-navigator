import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { htmlEmbed, jsonLink, licenseLabel, plainTextCopy, type PublicObituary } from '../api/obituaries'
import { ObituaryDirectoryView, scopeLabel, type DirectoryViewProps } from './ObituaryDirectoryPage'
import { NoticeView } from './ObituaryNoticePage'
import { OpenDataView } from './ObituaryOpenDataPage'

const notice = (o: Partial<PublicObituary> = {}): PublicObituary => ({
  id: '1', slug: 'test-person-1', url: 'https://example.org/obituaries/test-person-1', full_name: 'Test <Person>',
  birth_date: null, death_date: '2026-12-01', age: null, city: 'Testville', region: null, state_code: 'AL', state: 'Alabama',
  obituary_text: 'First line.\n\nSecond & last.', photo_url: null,
  service_details: { date: '2026-12-05', location_name: 'Chapel', livestream_url: 'javascript:alert(1)' },
  source: { type: 'family' }, license_type: 'CC-BY-4.0', license_url: 'https://creativecommons.org/licenses/by/4.0/',
  attribution: 'Obituary of Test Person, via CommunityOne, CC BY 4.0', published_at: '2026-12-02T00:00:00Z',
  updated_at: '2026-12-02T00:00:00Z', match_snippet: null, ...o,
})
const wrap = (el: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)
const view = (p: Partial<DirectoryViewProps> = {}) =>
  wrap(<ObituaryDirectoryView data={{ items: [], page: 1, limit: 20, total: 0 }} loading={false} error={false} q="" city="" state="" page={1} onSubmit={() => {}} onPage={() => {}} {...p} />)

describe('obituary pages (#3244)', () => {
  it('shows a plain empty state and no notice when nothing is published', () => {
    const html = view()
    expect(html).toContain('No notices have been published yet.')
    expect(html).not.toContain('data-obit-card')
  })
  it('says a search found nothing, and labels the scope', () => {
    expect(view({ q: 'smith', state: 'AL' })).toContain('No published notices match this search.')
    expect(scopeLabel('smith', 'Testville', 'AL')).toBe('Testville, Alabama · matching “smith”')
    expect(scopeLabel('', '', '')).toBe('All places')
  })
  it('each card shows the licence badge and the attribution', () => {
    const html = view({ data: { items: [notice({ license_type: 'CC0' })], page: 1, limit: 20, total: 1 } })
    expect(html).toContain('CC0 1.0')
    expect(html).toContain('data-obit-attribution')
    expect(html).toContain('Obituary of Test Person')
  })
  it('licence labels', () => {
    expect(licenseLabel('CC-BY-4.0')).toBe('CC BY 4.0')
    expect(licenseLabel('CC0')).toBe('CC0 1.0')
  })
  it('copy formats carry the attribution, escape HTML and link the JSON', () => {
    const o = notice()
    expect(plainTextCopy(o)).toContain('Second & last.')
    expect(plainTextCopy(o)).toContain(o.attribution)
    const h = htmlEmbed(o)
    expect(h).toContain('Test &lt;Person&gt;')
    expect(h).toContain('Second &amp; last.')
    expect(h).toContain(o.attribution)
    expect(jsonLink(o, 'https://x.org')).toBe('https://x.org/api/v1/public/obituaries/test-person-1')
  })
  it('notice page has service details, share buttons, reuse drawer, licence; drops an unsafe livestream link', () => {
    const html = wrap(<NoticeView o={notice()} origin="https://x.org" />)
    expect(html).toContain('data-obit-service')
    expect(html).toContain('data-obit-share')
    expect(html).toContain('Reuse this notice')
    expect(html).toContain('data-obit-license-note')
    expect(html).not.toContain('javascript:')
    const ok = wrap(<NoticeView o={notice({ service_details: { livestream_url: 'https://live.example/x' } })} origin="https://x.org" />)
    expect(ok).toContain('Watch the livestream')
  })
  it('open-data page states the licences, endpoints, feed, rate limit and the privacy rule', () => {
    const html = wrap(<OpenDataView />)
    for (const s of ['CC BY 4.0', 'CC0 1.0', '/api/v1/public/obituaries', '/obituaries/feed.xml', '100 requests a minute', 'Living people', 'data-obit-license-note'])
      expect(html).toContain(s)
  })
})
