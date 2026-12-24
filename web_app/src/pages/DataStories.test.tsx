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

describe('DataStories scope controls (#5117, #5166)', () => {
  it('shows only the city-to-state broaden link at city scope and matches the Topics / Stories nav label', () => {
    const html = draw('/stories?state=AL&city=Tuscaloosa')
    expect(html).toContain('<p class="folio-eyebrow">Topics / Stories</p>')
    expect(html).toContain('Topics / Stories · Tuscaloosa, Alabama')
    expect(html).toContain('data-testid="stance-scope"')
    expect(html).toContain('All of Alabama')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('Change town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('omits the duplicate scope bar at state scope because the heading and header toggle carry it', () => {
    const html = draw('/stories?state=AL')
    expect(html).toContain('Topics / Stories · Alabama')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toMatch(/>National<\/button>/)
  })

  it('omits the duplicate scope bar at national scope because the heading and header toggle carry it', () => {
    const html = draw('/stories')
    expect(html).toContain('Topics / Stories · National')
    expect(html).not.toContain('data-testid="stance-scope"')
    expect(html).not.toContain('Choose your town')
  })
})
