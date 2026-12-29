// The All view (#5568): a few of every kind, each with the count its own list has.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

import AllResults, { ALL_PER_KIND, type AllListKind } from './AllResults'

const params = { q: 'testville' }
const KINDS: AllListKind[] = [
  { key: 'decisions', label: 'Decisions', count: '58' },
  { key: 'topics', label: 'Topics', count: '2' },
  { key: 'jurisdictions', label: 'Towns and places', count: '4' },
]
const row = (title: string) => ({ title })

function draw({ town = 'Testville', query = 'testville', placeAsked = false } = {}) {
  const qc = new QueryClient()
  const put = (key: string, rows: { title: string }[]) =>
    qc.setQueryData(['unified-search-all', { ...params, types: key, limit: ALL_PER_KIND, page: 1 }], { results: { [key]: rows } })
  put('decisions', [row('A decision')])
  put('topics', [])
  put('jurisdictions', [row(town)])
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <AllResults
        kinds={KINDS}
        query={query}
        placeAsked={placeAsked}
        params={params}
        onSeeAll={() => {}}
        empty={null}
        renderRows={(key, rows) => <p>{`${key}: ${rows.map((r) => r.title).join()}`}</p>}
      />
    </QueryClientProvider>,
  )
}
const order = (html: string) => [...html.matchAll(/data-testid="search-all-([a-z]+)"/g)].map((m) => m[1])

describe('the All view', () => {
  it('heads each kind with its count and a way to the whole list', () => {
    const html = draw()
    expect(html).toContain('data-testid="search-all"')
    expect(html).toContain('aria-label="See all: Decisions, 58"')
    expect(html).toMatch(/Decisions <span[^>]*>58<\/span>/)
    expect(html).toContain('decisions: A decision')
  })
  it('puts towns first when the words name one, and in their usual place when they don’t', () => {
    expect(order(draw())[0]).toBe('jurisdictions')
    expect(order(draw({ query: 'bees', town: 'Beesville' }))[0]).toBe('decisions')
    expect(order(draw({ query: '', placeAsked: true }))[0]).toBe('jurisdictions')
  })
})
