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
  it('uses a real Home › Data Stories › State › City breadcrumb at city scope without a fake eyebrow or duplicate scope bar', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toContain('aria-label="Breadcrumb"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Data Stories<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories\?state=AL"[^>]*>Alabama<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Tuscaloosa<\/span>/)
    expect(html).toContain('Data Stories · Tuscaloosa, Alabama')
    // The section keeps the top nav's name (#5166); only the old unlinked eyebrow is gone.
    expect(html).not.toContain('<p class="folio-eyebrow">Data Stories</p>')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('Change town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home › Data Stories › State at state scope with Data Stories broadening to national', () => {
    const html = draw('/stories?state=AL')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Data Stories<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Alabama<\/span>/)
    expect(html).toContain('Data Stories · Alabama')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('uses Home › Data Stories at national scope', () => {
    const html = draw('/stories')
    expect(html).toContain('data-testid="stories-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/"[^>]*>Home<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Data Stories<\/span>/)
    expect(html).toMatch(/data-testid="stories-scope-title">Data Stories<\/h1>/)
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
  })

  it('links the map, which is no longer in the header (#5174)', () => {
    for (const url of ['/stories', '/stories?state=AL&city=Tuscaloosa']) {
      expect(draw(url)).toMatch(/<a[^>]*href="\/data-explorer\/map\/us\/2024\/median_household_income"[^>]*>Map your state/)
    }
  })

  it('widens the place through crumbs that drop the map drill (#2337, #5177)', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa&map_state=GA')
    const crumbs = /<nav aria-label="Breadcrumb"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? ''
    expect(crumbs).toMatch(/href="\/stories\?state=AL"/)
    expect(crumbs).toMatch(/href="\/stories"/)
    expect(crumbs).not.toContain('map_state')
  })

  it('puts the Data Maps Explorer before the topics, and makes each tile one link with no buttons (#5250)', () => {
    const html = draw('/stories?state=AL')
    expect(html.indexOf('Data Maps Explorer')).toBeGreaterThan(0)
    expect(html.indexOf('Data Maps Explorer')).toBeLessThan(html.indexOf('data-testid="stories-index"'))
    const tile = /<li data-story-card="dc"[\s\S]*?<\/li>/.exec(html)![0]
    expect(tile.match(/<a /g)).toHaveLength(1)
    expect(tile).toMatch(/<a[^>]*href="\/stories\/data-centers/)
    expect(tile).toContain('aria-label="Data centers: Explore local decisions"')
    expect(tile).toContain('data-story-picture="data-centers"')
    expect(tile).toMatch(/alabama|state=AL/)
    expect(tile).not.toContain('folio-btn')
  })

  it('keeps the coming-soon topics, the topic list, other ways to look and the neutral line (#5250)', () => {
    const html = draw('/stories')
    expect(html).toContain('Coming soon')
    for (const to of ['/where-towns-stand', '/decisions-map', '/policy-map', '/jurisdictions']) expect(html).toContain(`href="${to}"`)
    expect(html).toContain('takes no position')
    expect(html).toMatch(/href="\/browse-topics"/)
  })
})
