import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import TopicStory from './TopicStory'

vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))
// The Overview's topic follow button (#3578) reads the sign-in; signed out, it shows Follow and asks for no follow data.
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('../hooks/useTopicStories', () => ({
  useTopicStories: () => ({
    stories: {
      fluoride: { slug: 'fluoride', topicId: 1, title: 'Fluoride', subject: 'Fluoride', lede: '', meetings: 10 },
      guns: { slug: 'guns', topicId: 2, title: 'Guns', subject: 'Guns', lede: '', meetings: 40 },
    },
    live: [],
  }),
}))

function makeFacts(meetings: number, stateMeetings = 20): TopicCaptionFacts {
  return {
    topic: 'guns',
    topic_id: 2,
    scope: { level: 'city', state_code: 'AL', state: 'Alabama', city: 'Tuscaloosa' },
    meetings,
    states: [{ state_code: 'AL', state: 'Alabama', meetings: stateMeetings, population: null }],
    top_state: 'AL',
    ratio_to_next: null,
    place: 'Tuscaloosa',
    places: [{ name: 'Tuscaloosa', meetings }],
    speakers: null,
    lean_meetings: 0,
    public_against_meetings: 0,
    public_for_meetings: 0,
    disagreement_meetings: 0,
    disagreement_states: 0,
  }
}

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

afterEach(() => vi.unstubAllGlobals())

function stubBrowserWindow(pathname: string) {
  vi.stubGlobal('window', {
    location: { pathname, href: `https://opennavigator.us${pathname}`, origin: 'https://opennavigator.us' },
    matchMedia: () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }),
  })
}

it('honors ?city= when the city has enough meetings: label, queries, and onward links move together (#1186)', () => {
  stubBrowserWindow('/stories/guns')
  const client = new QueryClient()
  client.setQueryData(['topic-status', 'guns'], {
    topic_id: 2, name: 'Guns', query_id: 'guns', source: 'curated', status: 'active', merged_into: null,
  })
  client.setQueryData(['caption-facts', 'guns', 'AL', 'Tuscaloosa'], makeFacts(8, 20))
  client.setQueryData(['story-scope', 'place-coords', 'AL'], { counts: { by_place: [] } })

  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/stories/guns?state=AL&city=Tuscaloosa">
        <TopicStory slug="guns" />
      </StaticRouter>
    </QueryClientProvider>,
  )

  const text = html.replace(/<[^>]+>/g, '')
  expect(text).toContain('Where gun control came up in Tuscaloosa, Alabama.')
  expect(html).toContain('state=AL&amp;city=Tuscaloosa')
  expect(html).toContain('/browse-topics?state=AL&amp;city=Tuscaloosa')
  expect(html).not.toContain('isn’t available yet')
  expect(html).not.toContain("isn't available yet")
  // State-only screens explain they show the state while at city scope.
  expect(text).toContain('Period comparison is counted by state, so it shows Alabama.')

  // Meetings and decisions queries include the city key.
  expect(client.getQueryCache().find({ queryKey: ['topic-story', 2, 'meetings', 'AL', 'Tuscaloosa', 'people', 'public', ''] })).toBeDefined()
  expect(client.getQueryCache().find({ queryKey: ['topic-story', 2, 'decisions', 'AL', 'Tuscaloosa', 'split'] })).toBeDefined()
  client.clear()
})

it('steps up to the state and explains why when a city has too few meetings (#1186, #1285)', () => {
  stubBrowserWindow('/stories/guns')
  const client = new QueryClient()
  client.setQueryData(['topic-status', 'guns'], {
    topic_id: 2, name: 'Guns', query_id: 'guns', source: 'curated', status: 'active', merged_into: null,
  })
  client.setQueryData(['caption-facts', 'guns', 'AL', 'Smalltown'], makeFacts(2, 20))
  client.setQueryData(['story-scope', 'place-coords', 'AL'], { counts: { by_place: [] } })

  const html = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/stories/guns?state=AL&city=Smalltown">
        <TopicStory slug="guns" />
      </StaticRouter>
    </QueryClientProvider>,
  )

  const text = html.replace(/<[^>]+>/g, '')
  expect(text).toContain('Where gun control came up in Alabama.')
  expect(text).toContain('Showing Alabama · Why?')
  expect(html).toContain('/browse-topics?state=AL"')
  expect(client.getQueryCache().find({ queryKey: ['topic-story', 2, 'meetings', 'AL', '', 'people', 'public', ''] })).toBeDefined()
  client.clear()
})
