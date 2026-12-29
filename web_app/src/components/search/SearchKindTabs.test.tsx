import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import SearchKindTabs from './SearchKindTabs'

const TABS = [
  { key: 'decisions', label: 'Decisions', icon: <span data-icon="d" />, count: '58' },
  { key: 'meetings', label: 'Meetings', icon: <span data-icon="m" />, count: '145' },
  { key: 'documents', label: 'Transcript passages', icon: <span data-icon="t" />, count: '341' },
]

describe('SearchKindTabs (#5123, #5568)', () => {
  it('renders the strip of kinds with aria-current on the active tab', () => {
    const html = renderToStaticMarkup(
      <SearchKindTabs tabs={TABS} activeKey="decisions" onSelect={vi.fn()} />,
    )
    expect(html).toContain('data-testid="search-result-tabs"')
    expect(html).toContain('aria-label="Result types"')
    expect(html).toMatch(/aria-current="page"[^>]*>[\s\S]*?Decisions[\s\S]*?58/)
    expect(html).toContain('Meetings')
    expect(html).toContain('Transcript passages')
  })

  it('pairs the strip with the scroll-edge fade rule in index.css', () => {
    const css = readFileSync(new URL('../../index.css', import.meta.url), 'utf8')
    expect(css).toMatch(/\[data-testid='search-result-tabs'\]:has\(nav\[data-more-right\]\)::after/)
    expect(css).toMatch(/\[data-testid='search-result-tabs'\]:has\(nav\[data-more-left\]\)::before/)
  })
})
