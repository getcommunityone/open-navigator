import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Dot, DotsSpec } from '../../utils/stanceGame'
import { CountBars, RecordList } from './FitDisplay'

// Test-only wording: nothing here is served by the app.
const spec = (dots: Dot[]): DotsSpec => ({
  kind: 'dots',
  title: 'Test passages',
  source: 'test',
  note: null,
  unit: 'meeting passage',
  groups: [{ key: 'g', label: 'Group', shown: dots.length, total: dots.length, share: null, heading: 'Group', dots }],
  drawn: dots.length,
  grandTotal: dots.length,
  perDot: 1,
  dotMeans: 'One square is one passage',
})
const dot = (extra: Partial<Dot> = {}): Dot => ({ id: '1', title: 'Test Board meeting', place: 'Testville, TS', date: '2025-01-02', url: 'https://example.test/v?t=95s', ...extra })

// #1676: a passage row says what the reader will hear (CLAUDE.md, "Show the Match Evidence on Filtered Tiles").
describe('RecordList', () => {
  it('shows the quoted words under the title, with the matched term marked', () => {
    const html = renderToStaticMarkup(<RecordList spec={spec([dot({ quote: 'we heard about the <mark>test term</mark> tonight' })])} showStatus={false} />)
    expect(html).toContain('<blockquote')
    expect(html).toMatch(/<mark[^>]*>test term<\/mark>/)
    expect(html).toContain('we heard about the')
    expect(html).not.toContain('&lt;mark&gt;')
  })
  it('names the speaker and role beside the quote when the record has them', () => {
    const html = renderToStaticMarkup(<RecordList spec={spec([dot({ quote: 'the <mark>test term</mark>', speakerName: 'Test S.', role: 'Resident' })])} showStatus={false} />)
    expect(html).toContain('Test S.')
    expect(html).toContain('Resident')
  })
  it('adds no quote to a record that has none', () => {
    const html = renderToStaticMarkup(<RecordList spec={spec([dot(), dot({ id: '2', quote: '   ' })])} showStatus={false} />)
    expect(html).not.toContain('<blockquote')
    expect(html).toContain('Test Board meeting')
  })
  // #1700: a site's title never leaves the page; its source is a named line with its own link.
  it('draws a record dot title as plain text, with the source line after the meta', () => {
    const html = renderToStaticMarkup(
      <RecordList spec={spec([dot({ url: 'https://epoch.ai/x', source: { name: 'Epoch AI', url: 'https://epoch.ai/x' } })])} showStatus={false} />,
    )
    expect(html).toContain('<span>Test Board meeting</span>')
    expect(html).not.toMatch(/<a [^>]*>Test Board meeting/)
    expect(html.indexOf('Testville')).toBeLessThan(html.indexOf('Source: Epoch AI'))
    expect(html).toContain('Open on epoch.ai ↗')
  })
  it('still links the title of a dot that is not a record dot', () => {
    const html = renderToStaticMarkup(<RecordList spec={spec([dot()])} showStatus={false} />)
    expect(html).toMatch(/<a href="https:\/\/example.test[^>]*>Test Board meeting<\/a>/)
  })
})

// #3188: a count bar is a real count, so each one is a box a particle flight can land on.
describe('CountBars boxes', () => {
  it('draws one data-box per real bar, grouped by its label', () => {
    const html = renderToStaticMarkup(<CountBars label="Test counts" rows={[{ label: 'Alpha', count: 5 }, { label: 'Beta', count: 3 }]} />)
    expect(html.match(/data-box=""/g)).toHaveLength(2)
    expect(html).toMatch(/data-box="" data-group="Alpha"/)
  })
  it('draws no box when there are no counts', () => {
    expect(renderToStaticMarkup(<CountBars label="Test counts" rows={[]} />)).not.toContain('data-box')
  })
})
