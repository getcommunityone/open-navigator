// #5243: with a state chosen, a menu count that covers the whole country says so. Test-only numbers: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import SearchBrowse from './SearchBrowse'

function render(stateCode?: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  const row = (order: number, scope: 'state' | 'national') => ({ transcript_count: 10 + order, has_transcripts: true, order, scope })
  qc.setQueryData(['home-v9-directory-counts', stateCode, !stateCode], {
    byType: {
      topic: row(1, stateCode ? 'state' : 'national'),
      question: row(2, 'national'),
      cause: row(3, 'national'),
      place: row(4, stateCode ? 'state' : 'national'),
    },
  })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <SearchBrowse stateCode={stateCode} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('SearchBrowse counts', () => {
  it('labels the question and cause counts nationwide under a state, and leaves the state counts alone', () => {
    const out = render('AL')
    expect(out).toContain('aria-label="12 meetings nationwide"')
    expect(out).toContain('aria-label="13 meetings nationwide"')
    expect(out).toContain('aria-label="11 meetings"')
    expect(out).toContain('aria-label="14 meetings"')
  })
  it('says nothing extra on the national page', () => expect(render()).not.toContain('nationwide'))
})
