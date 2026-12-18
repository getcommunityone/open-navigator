// Release review v1.0.0-rc.1 (2026-12-18): the API example runs against the real API, and the data counts are live.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import Developers from './Developers'

function render(stats: object | null): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  qc.setQueryData(['national-stats'], stats)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <Developers />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Developers (release review)', () => {
  it('shows a search example with the full host and the response shape the API returns', () => {
    const html = render(null)
    expect(html).toContain('https://www.communityone.com/api/search/')
    expect(html).toContain('&#x27;types&#x27;: &#x27;meetings&#x27;')
    expect(html).toContain('[&#x27;results&#x27;][&#x27;meetings&#x27;]')
    expect(html).toContain('[&#x27;metadata&#x27;].get(&#x27;date&#x27;)')
    expect(html).not.toContain('snippet')
  })

  it('shows no typed-in counts', () => {
    const html = render(null)
    for (const n of ['925', '43,726', '6,913']) expect(html).not.toContain(n)
    expect(html).not.toContain('nonprofits</li>')
    expect(html).not.toContain('Counts as of')
  })

  it('shows the live counts, dated, when the rollup has them', () => {
    const html = render({ nonprofits: 1957511, events: 356679, last_updated: '2026-12-16T03:13:14Z' })
    expect(html).toContain('1,957,511 nonprofits')
    expect(html).toContain('356,679 meetings')
    expect(html).toContain('Counts as of December 16, 2026')
  })
})
