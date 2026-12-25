import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { activeSite } from '../topicSites/topicSites'
import DataStory from './DataStory'

vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))

// The story reads its own address and the screen's size as it draws.
beforeEach(() => {
  vi.stubGlobal('window', { location: { pathname: '/stories/data-centers', search: '', origin: 'https://x.test', href: 'https://x.test/stories/data-centers' }, matchMedia: () => ({ matches: false }), innerWidth: 1440, innerHeight: 900, addEventListener: () => {}, removeEventListener: () => {} })
})
afterEach(() => vi.unstubAllGlobals())

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false, isLoading: false }) }))

function render(query: string, setting: string) {
  const client = new QueryClient()
  const out = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location={`/stories/data-centers${query}`}>
        <DataStory site={activeSite('data-centers', new URLSearchParams(query), setting)} />
      </StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return out
}

it('opens the story while the switch is off, and from any old screen link when it is on', () => {
  for (const out of [render('', ''), render('?screen=sites', 'data-centers')]) {
    expect(out).not.toContain('data-testid="topic-site"')
    expect(out).toContain('data-screen="sites"')
    expect(out).toContain('data-screen="nonprofits"')
  }
})

it('opens a front page with a tile per page, and each page with only its own screens', () => {
  const front = render('', 'data-centers')
  expect(front).toContain('data-testid="topic-site-tiles"')
  expect(front).not.toContain('data-screen=')
  // The news list shows once, on Latest (#5357).
  expect(front).toContain('section=latest')
  expect(front).not.toContain('In the news')
  expect(render('?section=latest', 'data-centers')).toContain('In the news')
  const decisions = render('?section=decisions', 'data-centers')
  expect([...decisions.matchAll(/data-screen="([^"]+)"/g)].map((m) => m[1])).toEqual(['decisions', 'agendas'])
})
