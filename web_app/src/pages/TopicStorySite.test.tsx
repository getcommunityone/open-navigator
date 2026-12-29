import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stateShareLine } from '../components/topic-site/TopicSiteState'
import { NOTHING_YET, tileLine } from '../components/topic-site/TopicSitePage'
import { TOPIC_SITES, activeSite } from '../topicSites/topicSites'
import TopicStory from './TopicStory'

let savedLocation: { state: string; city: string } | null = null
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: savedLocation }), useSavedLocation: () => savedLocation }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('../hooks/useTopicStories', async () => {
  const { TOPIC_SITES: sites } = await import('../topicSites/topicSites')
  const stories = Object.fromEntries(Object.values(sites).map((s) => [s.slug, { slug: s.slug, topicId: s.topicId, title: s.name, subject: s.name, lede: '', meetings: 40 }]))
  return { useTopicStories: () => ({ stories, live: [] }) }
})
// #5579: the panel is loaded lazily and loads leaflet, which reads `window` as it loads. That can be after these tests have taken
// their stand-in window away, and it fails the run after every test has passed (as in #4118).
vi.mock('../components/stance/ConferencesPanel', () => ({ default: () => null }))
beforeEach(() => {
  savedLocation = null
  vi.stubGlobal('window', { location: { pathname: '/', search: '', origin: 'https://x.test', href: 'https://x.test/' }, matchMedia: () => ({ matches: false }), innerWidth: 1440, innerHeight: 900, addEventListener: () => {}, removeEventListener: () => {} })
})
afterEach(() => vi.unstubAllGlobals())

function render(slug: string, query: string, setting = 'all', pathSuffix = '', seed?: (client: QueryClient) => void) {
  const client = new QueryClient()
  client.setQueryData(['topic-status', slug], { topic_id: TOPIC_SITES[slug]!.topicId, name: slug, query_id: slug, source: 'curated', status: 'active', merged_into: null })
  seed?.(client)
  const out = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location={`/stories/${slug}${pathSuffix}${query}`}>
        <TopicStory slug={slug} site={activeSite(slug, new URLSearchParams(query), setting)} />
      </StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return out
}
const screens = (html: string) => [...html.matchAll(/data-screen="([^"]+)"/g)].map((m) => m[1])
const SITES = Object.values(TOPIC_SITES).filter((s) => s.slug !== 'data-centers')

describe.each(SITES.map((s) => [s.slug, s] as const))('%s', (slug, site) => {
  it('opens the story while the switch is off, and from any old screen link when it is on', () => {
    for (const out of [render(slug, '', ''), render(slug, '?screen=overview')]) {
      expect(out).not.toContain('data-testid="topic-site"')
      expect(screens(out)).toContain('overview')
    }
  })
  it('has a front page with a tile per page', () => {
    const front = render(slug, '')
    expect(front).toContain('data-testid="topic-site-tiles"')
    expect(screens(front)).toEqual([])
    expect(front).toContain('In the news')
    for (const s of site.sections) expect(front).toContain(`section=${s.id}`)
  })
  it('opens each page with its own screens, in order, or asks for a town', () => {
    for (const s of site.sections) {
      const out = render(slug, `?section=${s.id}`)
      if (s.town) expect(out).toContain('data-testid="topic-site-pick-town"')
      expect(screens(out), s.id).toEqual(s.town ? [] : s.screens)
    }
  })
})

it('a tile speaks for the first screen with a record, and waits for one still loading', () => {
  const lines: Record<string, string | null> = { a: NOTHING_YET, b: 'Three measures.', c: null }
  const lineOf = (id: string) => lines[id]!
  expect(tileLine(['a', 'b'], lineOf)).toBe('Three measures.')
  expect(tileLine(['a', 'c'], lineOf)).toBeNull()
  expect(tileLine(['a'], lineOf)).toBe(NOTHING_YET)
})

it('gives a state’s share only with enough recorded meetings', () => {
  expect(stateShareLine(5, 19)).toBeNull()
  expect(stateShareLine(2, 200)).toBeNull()
  expect(stateShareLine(5, null)).toBeNull()
  expect(stateShareLine(24, 200)).toBe('12% of the 200 meetings we have recorded there.')
  expect(stateShareLine(3, 9000)).toBe('Under 1% of the 9,000 meetings we have recorded there.')
})

describe('round 2 topic site fixes (#5303)', () => {
  it('shows National scope on short-term rentals Other states even when the address has a state', () => {
    const out = render('short-term-rentals', '?section=others', 'all', '/alabama')
    const scopeMatch = out.match(/data-testid="topic-site-scope"[\s\S]*?<\/div>/)
    expect(scopeMatch?.[0]).toContain('National')
    expect(scopeMatch?.[0]).not.toContain('Alabama')
  })
  it('uses the saved town on town sections when the address has no city', () => {
    savedLocation = { state: 'AL', city: 'Tuscaloosa' }
    for (const [slug, section] of [
      ['license-plate-readers', 'town'],
      ['license-plate-readers', 'ask'],
      ['homelessness-and-shelters', 'shelter'],
    ] as const) {
      const out = render(slug, `?section=${section}`, 'all', '', (client) => {
        client.setQueryData(['caption-facts', slug, 'AL', 'Tuscaloosa'], {
          scope: { state_code: 'AL', city: 'Tuscaloosa' },
          meetings: 12,
          states: [{ state_code: 'AL', meetings: 40 }],
          wider: [],
        })
        client.setQueryData(['story-scope', 'place-coords', 'AL'], { counts: { by_place: [] } })
        client.setQueryData(['topic-site', 'place', 'AL', 'Tuscaloosa'], { jurisdiction_id: 'j1', name: 'Tuscaloosa', state_code: 'AL' })
      })
      expect(out, `${slug}:${section}`).not.toContain('data-testid="topic-site-pick-town"')
      const scopeMatch = out.match(/data-testid="topic-site-scope"[\s\S]*?<\/div>/)
      expect(scopeMatch?.[0], `${slug}:${section}`).toContain('Tuscaloosa, Alabama')
    }
  })
})
