import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import DataStories from './DataStories'

vi.mock('../hooks/useTopicStories', () => ({
  useTopicStories: () => ({
    topics: [],
    stories: [],
    live: [],
    pending: false,
    failed: false,
  }),
}))

vi.mock('../api/topics', () => ({
  fetchTopicCaptionFacts: vi.fn().mockResolvedValue(null),
}))

const draw = (path: string) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <DataStories />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('DataStories breadcrumbs and scope controls (#5117, #5177)', () => {
  it('uses a real Home / Stories / State / City breadcrumb at city scope without a fake eyebrow or duplicate scope bar', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toContain('aria-label="Breadcrumb"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Stories<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories\?state=AL"[^>]*>Alabama<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Tuscaloosa<\/span>/)
    expect(html).toContain('Stories · Tuscaloosa, Alabama')
    expect(html).not.toContain('Topics / Stories')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('Change town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home / Stories / State at state scope with Stories broadening to national', () => {
    const html = draw('/stories?state=AL')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Stories<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Alabama<\/span>/)
    expect(html).toContain('Stories · Alabama')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home / Stories at national scope', () => {
    const html = draw('/stories')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/"[^>]*>Home<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Stories<\/span>/)
    expect(html).toContain('Stories · National')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
  })
})
