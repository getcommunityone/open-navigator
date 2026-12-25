import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import BrowseCauses from './BrowseCauses'

vi.mock('../api/trending', () => ({
  fetchTrendingCauses: vi.fn(async () => ({ causes: [], total: 0 })),
}))

vi.mock('../components/DecisionCardList', () => ({
  default: (props: { causeId?: string; state?: string; city?: string }) => (
    <div data-testid="decision-list">
      cause={props.causeId ?? 'all'} state={props.state ?? 'us'} city={props.city ?? 'none'}
    </div>
  ),
}))

vi.mock('../components/actions/RecordActions', () => ({
  default: () => null,
}))

const NATIONAL_CAUSES = [
  {
    cause_id: 'housing',
    name: 'Housing',
    icon: '🏠',
    category: 'community',
    meeting_count: 40,
  },
  {
    cause_id: 'climate',
    name: 'Climate',
    icon: '🌍',
    category: 'environment',
    meeting_count: 12,
  },
]

function renderWithCache(
  path: string,
  cacheEntries: Array<{ key: unknown[]; data: unknown }>,
): string {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  for (const entry of cacheEntries) {
    client.setQueryData(entry.key, entry.data)
  }
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <BrowseCauses />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('BrowseCauses place scope (#5304)', () => {
  it('shows nationwide causes labelled nationwide when state scope has no cause rows', () => {
    const html = renderWithCache('/browse-causes?state=AL', [
      { key: ['browse-causes', 'AL', null], data: { causes: [], total: 0 } },
      { key: ['browse-causes', null, null], data: { causes: NATIONAL_CAUSES, total: 2 } },
    ])
    expect(html).toContain('No cause data for AL; showing nationwide causes.')
    expect(html).not.toContain('No causes discussed in AL yet.')
    expect(html).toContain('Housing')
    expect(html).toContain('Climate')
    expect(html).not.toContain('>40<')
    expect(html).toContain('cause=all state=AL city=none')
  })

  it('shows nationwide causes labelled nationwide when city scope has no cause rows', () => {
    const html = renderWithCache('/browse-causes?state=AL&city=Tuscaloosa', [
      { key: ['browse-causes', 'AL', 'Tuscaloosa'], data: { causes: [], total: 0 } },
      { key: ['browse-causes', null, null], data: { causes: NATIONAL_CAUSES, total: 2 } },
    ])
    expect(html).toContain('No cause data for Tuscaloosa; showing nationwide causes.')
    expect(html).not.toContain('No causes discussed in Tuscaloosa yet.')
    expect(html).not.toContain('>40<')
    expect(html).toContain('cause=all state=AL city=Tuscaloosa')
  })

  it('keeps the selected cause scoped to the place in DecisionCardList', () => {
    const html = renderWithCache('/browse-causes?state=AL&cause_id=housing', [
      { key: ['browse-causes', 'AL', null], data: { causes: [], total: 0 } },
      { key: ['browse-causes', null, null], data: { causes: NATIONAL_CAUSES, total: 2 } },
    ])
    expect(html).toContain('No cause data for AL; showing nationwide causes.')
    expect(html).toContain('cause=housing state=AL city=none')
  })

  it('shows empty message when both place and nationwide cause lists are empty', () => {
    const html = renderWithCache('/browse-causes?state=AL', [
      { key: ['browse-causes', 'AL', null], data: { causes: [], total: 0 } },
      { key: ['browse-causes', null, null], data: { causes: [], total: 0 } },
    ])
    expect(html).toContain('No causes available yet.')
  })

  it('does not show the nationwide note when place-scoped causes exist', () => {
    const html = renderWithCache('/browse-causes?state=AL', [
      { key: ['browse-causes', 'AL', null], data: { causes: [NATIONAL_CAUSES[0]], total: 1 } },
    ])
    expect(html).not.toContain('showing nationwide causes')
    expect(html).toContain('>40<')
    expect(html).toContain('Housing')
  })
})
