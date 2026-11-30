import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import TopicStory from './TopicStory'

vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../hooks/useTopicStories', () => ({
  useTopicStories: () => ({
    stories: {
      fluoride: { slug: 'fluoride', topicId: 1, title: 'Fluoride', subject: 'Fluoride', lede: '', meetings: 10 },
    },
    live: [],
  }),
}))

it('waits for state caption facts before mounting the topic screens', () => {
  const client = new QueryClient()
  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/stories/fluoride?state=FL">
        <TopicStory slug="fluoride" />
      </StaticRouter>
    </QueryClientProvider>,
  )

  expect(html).toContain('Loading the story for Florida')
  expect(client.getQueryCache().findAll({ queryKey: ['topic-story'] })).toHaveLength(0)
  client.clear()
})
