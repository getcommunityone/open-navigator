// /your-town asks which town with the ZIP or city box itself (release review v1.0.0-rc.1, 2026-12-18). Test places only.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: vi.fn() }) }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))

import YourTown from './YourTown'

function draw(at: string, seed?: [unknown[], unknown]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
  if (seed) qc.setQueryData(seed[0], seed[1])
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>
        <YourTown />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Pick your town', () => {
  it('has the find box itself, not a button that opens another one, and still links to every place', () => {
    const html = draw('/your-town')
    expect(html).toContain('data-testid="pick-your-town"')
    expect(html).toContain('Pick your town')
    expect(html).toMatch(/<input[^>]*>/)
    expect(html).toMatch(/type="submit"[^>]*>Find my town</)
    expect(html).toContain('href="/jurisdictions"')
  })
  it('says when we have no page for a place, and keeps the box', () => {
    const html = draw('/your-town?state=AL&city=Nowhere', [['place', 'by-name', 'AL', 'Nowhere'], null])
    expect(html).toContain('We don&#x27;t have a page for Nowhere, AL yet.')
    expect(html).toMatch(/<input[^>]*>/)
  })
})
