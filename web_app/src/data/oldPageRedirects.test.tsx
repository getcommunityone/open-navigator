import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, matchPath } from 'react-router-dom'

const nav = vi.hoisted(() => ({ to: null as null | { pathname: string; search: string; hash: string } }))
vi.mock('react-router-dom', async (load) => ({
  ...(await load<typeof import('react-router-dom')>()),
  Navigate: ({ to }: { to: typeof nav.to }) => {
    nav.to = to
    return null
  },
}))

import KeepQueryRedirect from '../components/KeepQueryRedirect'
import { OLD_PAGE_REDIRECTS } from './oldPageRedirects'

function open(url: string): string {
  const row = OLD_PAGE_REDIRECTS.find((r) => matchPath(r.from, url.split('?')[0]))
  if (!row) return 'no redirect'
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[url]}>
      <KeepQueryRedirect to={row.to} params={row.params} rename={row.rename} hash={row.hash} />
    </MemoryRouter>,
  )
  return nav.to ? nav.to.pathname + nav.to.search + nav.to.hash : 'no redirect'
}

const QUERY = 'state=AL&city=Tuscaloosa&q=fluoride'

describe('old pages (#4211)', () => {
  const expected: Record<string, string> = {
    '/search': '/stories',
    '/documents': '/stories',
    '/services': '/explore',
    '/nonprofits-hf': '/nonprofits',
    '/support': '/chat',
    '/home-original': '/',
    '/design-lab': '/',
    '/design-lab/muse-wonder/search': '/',
    '/dashboard': '/data-explorer',
    '/analytics': '/data-explorer',
    '/heatmap': '/data-explorer',
    '/opportunities': '/policy-map',
    '/fact-checking': '/explore',
    '/debate-grader': '/explore',
    '/feed-setup': '/settings',
  }

  for (const [from, to] of Object.entries(expected)) {
    it(`${from} opens ${to} and keeps state, city and q`, () => {
      const out = open(`${from}?${QUERY}`)
      const url = new URL(out, 'http://x')
      expect(url.pathname).toBe(to)
      expect(url.searchParams.get('state')).toBe('AL')
      expect(url.searchParams.get('city')).toBe('Tuscaloosa')
      expect(url.searchParams.get('q')).toBe('fluoride')
    })
  }

  it('/feed-setup opens Settings on Following, where places, topics and email alerts are', () => {
    const url = new URL(open('/feed-setup'), 'http://x')
    expect(url.searchParams.get('section')).toBe('account')
    expect(url.searchParams.get('tab')).toBe('following')
  })

  it('/documents also chooses meeting documents, next to the kept query', () => {
    const url = new URL(open(`/documents?${QUERY}`), 'http://x')
    expect(url.searchParams.get('types')).toBe('meeting_documents')
  })

  it('/search keeps the words, the kind of result and the filters, and lands on the section (#5277)', () => {
    const url = new URL(open('/search?q=zoning&state=AL&city=Tuscaloosa&types=meetings,decisions&tab=meetings&sort=date_desc&page=2'), 'http://x')
    expect(url.pathname + url.hash).toBe('/stories#search')
    expect(Object.fromEntries(url.searchParams)).toEqual({
      q: 'zoning', state: 'AL', city: 'Tuscaloosa', types: 'meetings,decisions', tab: 'meetings', sort: 'date_desc', page: '2',
    })
  })

  it('/documents turns the old search= into q', () => {
    const url = new URL(open('/documents?state=GA&search=budget'), 'http://x')
    expect(url.searchParams.get('q')).toBe('budget')
    expect(url.searchParams.has('search')).toBe(false)
    expect(url.searchParams.get('state')).toBe('GA')
  })

  it('/services lands on the Find help section', () => {
    expect(open('/services?state=AL')).toBe('/explore?state=AL#explore-find-help')
  })

  it('every row of the table is covered above', () => {
    expect(OLD_PAGE_REDIRECTS.map((r) => r.from.replace('/*', '')).filter((f) => !(f in expected))).toEqual([])
  })

  it('goes home with no query left over', () => {
    expect(open('/home-original')).toBe('/')
  })
})
