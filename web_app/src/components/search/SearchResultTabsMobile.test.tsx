import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import SearchResultTabsMobile from './SearchResultTabsMobile'

const TABS = [
  { key: 'decisions', label: 'Decisions', icon: <span data-icon="d" />, count: '58' },
  { key: 'meetings', label: 'Meetings', icon: <span data-icon="m" />, count: '145' },
  { key: 'documents', label: 'Transcript passages', icon: <span data-icon="t" />, count: '341' },
  { key: 'bills', label: 'Bills', icon: <span data-icon="b" />, count: '334' },
]

describe('SearchResultTabsMobile (#5123, #5177, #5189)', () => {
  it('wraps result-type tabs without horizontal clipping and marks aria-current', () => {
    const html = renderToStaticMarkup(
      <SearchResultTabsMobile tabs={TABS} activeKey="decisions" onSelect={vi.fn()} />,
    )
    expect(html).toContain('data-testid="search-result-tabs"')
    expect(html).toContain('aria-label="Result types"')
    expect(html).toContain('flex-wrap')
    expect(html).not.toContain('overflow-x-auto')
    expect(html).toMatch(/aria-current="page"[^>]*>[\s\S]*?Decisions[\s\S]*?58/)
    expect(html).toContain('Meetings')
    expect(html).toContain('Transcript passages')
    expect(html).toContain('Bills')
    expect(html).not.toContain('search-tabs-prev')
    expect(html).not.toContain('search-tabs-next')
  })
})
