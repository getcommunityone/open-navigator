import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { inactiveTopics, dropInactive, type TopicDetail, type TopicSummary } from '../api/topics'
import TopicStory from './TopicStory'

vi.mock('react-router-dom', async (orig) => {
  const mod = await orig<typeof import('react-router-dom')>()
  return { ...mod, Navigate: ({ to }: { to: string }) => <span data-redirect={to} /> }
})
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))
vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => ({ stories: {}, live: [], pending: false, failed: false }) }))

function render(ref: string, search: string, detail: TopicDetail) {
  const client = new QueryClient()
  client.setQueryData(['topic-status', ref], detail)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location={`/stories/${ref}${search}`}>
        <TopicStory slug={ref} />
      </StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return html
}

it('redirects a merged theme to its curated slug, keeping every param', () => {
  const html = render('gun-violence', '?state=AL&city=Tuscaloosa&screen=3', {
    topic_id: 65, name: null, query_id: 'gun-violence', source: 'civicsearch', status: 'merged', merged_into: 'guns',
  })
  expect(html).toContain('data-redirect="/stories/guns?state=AL&amp;city=Tuscaloosa&amp;screen=3"')
})

it('shows the retired message with a scoped search link and no counts or map', () => {
  const html = render('color-references', '?state=AL&city=Tuscaloosa', {
    topic_id: 48, name: null, query_id: 'color-references', source: 'civicsearch', status: 'retired', merged_into: null,
  })
  expect(html).toContain('This topic was retired: it covered routine procedure rather than decisions.')
  expect(html).toContain('/search?q=color+references&amp;state=AL&amp;city=Tuscaloosa')
  expect(html).not.toMatch(/\d+ meetings?/)
  expect(html).not.toContain('<svg')
})

it('pills omit merged and retired themes', () => {
  const t = (topic_id: number, query_id: string, status: TopicSummary['status']): TopicSummary => ({
    topic_id, name: query_id, query_id, keywords: [], transcript_occurrences: 0, status,
  })
  const inactive = inactiveTopics([t(100001, 'guns', 'active'), t(65, 'gun-violence', 'merged'), t(48, 'color-references', 'retired')])
  const rows = [{ topic_id: 100001, slug: 'guns' }, { topic_id: 65, slug: 'gun-violence' }, { topic_id: 48, slug: 'color-references' }]
  expect(dropInactive(rows, inactive).map((r) => r.slug)).toEqual(['guns'])
  expect(dropInactive(rows, undefined)).toHaveLength(3)
})
