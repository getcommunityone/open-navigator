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

describe('DataStories breadcrumbs and scope controls (#5117, #5177, #5189)', () => {
  it('uses the uniform Home › Topics / Stories breadcrumb at city scope without repeating state/city or duplicate scope bars', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    const crumbText = crumbs.replace(/<[^>]+>/g, '')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(crumbs).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(crumbs).toMatch(/aria-current="page"[^>]*>Topics \/ Stories<\/span>/)
    expect(crumbText).not.toContain('Alabama')
    expect(crumbText).not.toContain('Tuscaloosa')
    expect(html).toContain('Topics / Stories · Tuscaloosa, Alabama')
    // The section keeps the top nav's name (#5166); only the old unlinked eyebrow is gone.
    expect(html).not.toContain('<p class="folio-eyebrow">Topics / Stories</p>')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('Change town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses the uniform Home › Topics / Stories breadcrumb at state scope while carrying state back to Home', () => {
    const html = draw('/stories?state=AL')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(crumbs).toMatch(/<a[^>]*href="\/\?state=AL"[^>]*>Home<\/a>/)
    expect(crumbs).toMatch(/aria-current="page"[^>]*>Topics \/ Stories<\/span>/)
    expect(crumbs).not.toContain('Alabama')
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

  it('drops map_state from the Home breadcrumb link (#2337, #5189)', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa&map_state=GA')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    expect(crumbs).toMatch(/href="\/\?state=AL&amp;city=Tuscaloosa"/)
    expect(crumbs).not.toContain('map_state')
  })
})
