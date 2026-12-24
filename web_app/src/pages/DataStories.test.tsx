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
  it('uses a real Home › Topics / Stories › State › City breadcrumb at city scope without a fake eyebrow or duplicate scope bar', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toContain('aria-label="Breadcrumb"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Topics \/ Stories<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories\?state=AL"[^>]*>Alabama<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Tuscaloosa<\/span>/)
    expect(html).toContain('Topics / Stories · Tuscaloosa, Alabama')
    // The section keeps the top nav's name (#5166); only the old unlinked eyebrow is gone.
    expect(html).not.toContain('<p class="folio-eyebrow">Topics / Stories</p>')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('Change town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home › Topics / Stories › State at state scope with Topics / Stories broadening to national', () => {
    const html = draw('/stories?state=AL')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Topics \/ Stories<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Alabama<\/span>/)
    expect(html).toContain('Topics / Stories · Alabama')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home › Topics / Stories at national scope', () => {
    const html = draw('/stories')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/"[^>]*>Home<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Topics \/ Stories<\/span>/)
    expect(html).toContain('Topics / Stories · National')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
  })

  it('widens the place through crumbs that drop the map drill (#2337, #5177)', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa&map_state=GA')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    expect(crumbs).toMatch(/href="\/stories\?state=AL"/)
    expect(crumbs).toMatch(/href="\/stories"/)
    expect(crumbs).not.toContain('map_state')
  })
})
