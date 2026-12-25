import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import TopicSiteDecisionSearch, { type DecisionHit } from './TopicSiteDecisionSearch'

const hit = (o: Partial<DecisionHit> = {}): DecisionHit => ({
  title: 'Sample festival permit', description: 'approved the <mark>festival</mark> permit', url: '/decisions/1',
  metadata: { jurisdiction: 'Testville', state_code: 'AL', outcome: 'Approved', meeting_date: '2026-12-01' }, ...o,
})
function page(data: unknown, state: string | null = 'AL', city: string | null = 'Testville') {
  const client = new QueryClient()
  client.setQueryData(['topic-site', 'decision-search', 'festival', state ?? '', city ?? ''], data)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/"><TopicSiteDecisionSearch search={{ q: 'festival', what: 'festivals' }} stateCode={state} city={city} /></StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return html
}
const some = (hits: DecisionHit[], total = hits.length) => ({ type_totals: { decisions: total }, results: { decisions: hits } })

describe('decisions that use the page’s words', () => {
  it('show the matched words and the day of the meeting, and open our own page', () => {
    const html = page(some([hit()]))
    expect(html).toContain('href="/decisions/1"')
    expect(html).not.toMatch(/[“”]/) // an AI wrote the summary: it is not anyone's quote
    expect(html).toMatch(/<mark[^>]*>festival<\/mark>/)
    expect(html).toContain('Testville, AL · Dec 1, 2026 · Approved')
    expect(html).toContain('Decisions in Testville, Alabama that mention festivals')
  })
  it('leave out a row with no matched words, and never link to another site', () => {
    const html = page(some([hit(), hit({ title: 'No evidence', description: 'a permit' }), hit({ title: 'Elsewhere', url: 'https://example.org' })]))
    expect(html).not.toContain('No evidence')
    expect(html).not.toContain('example.org')
  })
  it('send the reader to the same search for the rest, with the place kept', () => {
    const html = page(some([hit()], 41))
    expect(html).toContain('See all 41 in Search')
    expect(html).toContain('state=AL&amp;city=Testville')
  })
  it('say so when there are none, naming the place, even if Search guessed another spelling', () => {
    expect(page(some([]), null, null)).toContain('We found no decision on festivals in the United States.')
    expect(page({ ...some([hit()]), corrected_query: 'festive' })).toContain('We found no decision on festivals in Testville, Alabama.')
  })
})
