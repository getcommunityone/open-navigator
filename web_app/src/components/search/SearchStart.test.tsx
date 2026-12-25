// #5199: before a search the page offers the most discussed questions; SearchBrowse lists stay for /search.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import SearchBrowse from './SearchBrowse'
import SearchStart from './SearchStart'

function page(stateCode?: string): string {
  const client = new QueryClient()
  // Questions are loaded, so a trending row would have something to show.
  client.setQueryData(['home-v9-browse-top-items', stateCode, !stateCode], {
    question: [{ entity_id: 'q1', entity_name: 'Test question?', transcript_count: 1 }],
    topic: [],
    place: [],
    cause: [],
  })
  client.setQueryData(['search-start-questions'], [{ question_id: 'q9', canonical_text: 'Should we test things?', discussion_meeting_count: 2 }])
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <SearchStart stateCode={stateCode} onPick={() => undefined} />
        <SearchBrowse stateCode={stateCode} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('the Search page before a search', () => {
  it.each([undefined, 'AL'])('has no lookup links or trending questions (state: %s)', (stateCode) => {
    const out = page(stateCode)
    expect(out).not.toMatch(/Look something up|Trending questions|Test question/)
    expect(out).not.toMatch(/href="\/(who-governs|data-explorer|where-towns-stand)/)
  })

  it('offers the most discussed questions, and the four browse lists', () => {
    const out = page('AL')
    expect(out).toContain('Should we test things?')
    for (const name of ['questions', 'topics', 'causes', 'places']) expect(out).toContain(`Browse ${name}`)
  })
})
