// #4146: Data quality and Story quality are for admins only. The old addresses go to /admin and keep their query string,
// nothing public links to them, and every request the page makes carries the sign-in token.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'

const nav = vi.hoisted(() => ({ to: null as unknown }))
vi.mock('react-router-dom', async (orig) => ({
  ...(await orig<typeof import('react-router-dom')>()),
  Navigate: ({ to }: { to: unknown }) => {
    nav.to = to
    return null
  },
}))
const traced = vi.hoisted(() => ({ fetch: vi.fn() }))
vi.mock('../lib/api', () => ({ tracedFetch: traced.fetch }))

import DataExplorerLayout from '../components/DataExplorerLayout'
import KeepQueryRedirect from '../components/KeepQueryRedirect'
import appSource from '../App.tsx?raw'
import exploreSource from '../data/exploreActionPhases.ts?raw'
import routes from '../data/seo/routes.json'
import { fetchMissingYoutubeChannels } from '../api/jurisdictionMappingMissingYoutube'
import { fetchQualitySnapshot } from '../api/jurisdictionMappingSnapshot'
import { fetchUnmappedJurisdictions } from '../api/jurisdictionMappingUnmapped'
import * as youtube from '../api/jurisdictionMappingYoutubeDiagnostics'
import { ADMIN_STORY_QUALITY } from './adminPaths'

describe('the pages', () => {
  it('an old address keeps its query string', () => {
    renderToStaticMarkup(
      <MemoryRouter initialEntries={['/data-explorer/story-quality?story=housing&state=AL&city=Tuscaloosa']}>
        <KeepQueryRedirect to={ADMIN_STORY_QUALITY} />
      </MemoryRouter>,
    )
    expect(nav.to).toEqual({ pathname: '/admin/story-quality', search: '?story=housing&state=AL&city=Tuscaloosa', hash: '' })
  })
  it('each page is mounted once, under /admin, and the three old addresses redirect', () => {
    const admin = appSource.slice(appSource.indexOf('path="admin" element={<AdminLayout />}'))
    const block = admin.slice(0, admin.indexOf('</Route>'))
    for (const page of ['<JurisdictionMappingQualityPage />', '<StoryQualityPage />']) {
      expect(block).toContain(page)
      expect(appSource.split(page)).toHaveLength(2)
    }
    expect(appSource.match(/<KeepQueryRedirect to=\{ADMIN_/g)).toHaveLength(3)
  })
  it('nothing public links to them', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={['/data-explorer/scorecard']}>
        <DataExplorerLayout />
      </MemoryRouter>,
    )
    expect(html).toContain('Scorecard')
    expect(html).not.toMatch(/quality/i)
    expect(exploreSource).not.toContain('jurisdiction-quality')
    expect(JSON.stringify(routes)).not.toMatch(/(jurisdiction|story)-quality/)
  })
})

describe('the requests', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', { getItem: () => 'tok' })
    vi.stubGlobal('window', { location: { origin: 'http://localhost' } })
    traced.fetch.mockReset()
    traced.fetch.mockImplementation(async () => new Response('{}', { status: 200 }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('every mapping request carries the token', async () => {
    await fetchQualitySnapshot()
    await fetchUnmappedJurisdictions({ entity: 'county' } as never)
    await fetchMissingYoutubeChannels({ entity: 'county' } as never)
    await youtube.fetchYoutubeStateRollup({} as never)
    await youtube.fetchYoutubeChannelCoverage({} as never)
    await youtube.fetchYoutubeChannelDiagnostics({ state_code: 'AL' } as never)
    expect(traced.fetch).toHaveBeenCalledTimes(6)
    for (const [url, init] of traced.fetch.mock.calls) {
      expect(url).toContain('/api/jurisdiction-mapping/')
      expect(init.headers).toEqual({ Authorization: 'Bearer tok' })
    }
  })
  it('a server with no snapshot gives null, and any other failure is an error', async () => {
    traced.fetch.mockResolvedValueOnce(new Response('{}', { status: 404 }))
    expect(await fetchQualitySnapshot()).toBeNull()
    traced.fetch.mockResolvedValueOnce(new Response('{}', { status: 403 }))
    await expect(fetchQualitySnapshot()).rejects.toThrow('HTTP 403')
  })
})
