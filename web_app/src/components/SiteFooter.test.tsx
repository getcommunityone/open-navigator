// Release review v1.0.0-rc.1 (2026-12-18) + target sitemap item E (#5104, #5143).
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { expect, it } from 'vitest'
import SiteFooter from './SiteFooter'

const renderAt = (path = '/') =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <SiteFooter />
    </MemoryRouter>,
  )

const html = renderAt('/')

it('links Take action to /explore', () => {
  expect(html).toMatch(/<a[^>]*href="\/explore"[^>]*>Take action<\/a>/)
})

it('names the About section Our aims, still at #impact', () => {
  expect(html).toMatch(/<a[^>]*href="\/about#impact"[^>]*>Our aims<\/a>/)
  expect(html).not.toMatch(/>Impact</)
})

it('links Newsletters, Your alerts, and Chat & Contact in the footer (#5104, #5143)', () => {
  expect(html).toMatch(/<a[^>]*href="\/this-week\?view=archive"[^>]*>Newsletters<\/a>/)
  expect(html).toMatch(/<a[^>]*href="\/alerts"[^>]*>Your alerts<\/a>/)
  expect(html).toMatch(/<a[^>]*href="\/chat"[^>]*>Chat &amp; Contact<\/a>/)
})

it('carries active state and city query params on internal footer links (#5143)', () => {
  const scoped = renderAt('/stories?state=AL&city=Tuscaloosa')
  expect(scoped).toMatch(/<a[^>]*href="\/this-week\?state=AL&amp;city=Tuscaloosa&amp;view=archive"[^>]*>Newsletters<\/a>/)
})

it('keeps an anchor after the query (#5143 review)', () => {
  const scoped = renderAt('/stories?state=AL&city=Tuscaloosa')
  expect(scoped).toMatch(/href="\/about\?state=AL&amp;city=Tuscaloosa#impact"/)
})

it('carries a town page place onto footer links when cached (#5166)', () => {
  const client = new QueryClient()
  client.setQueryData(['place', 'tuscaloosa_0177256'], {
    jurisdiction_id: 'tuscaloosa_0177256',
    name: 'Tuscaloosa',
    state_code: 'AL',
    jurisdiction_type: 'city',
  })
  const townFooter = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/jurisdiction/tuscaloosa_0177256']}>
        <SiteFooter />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  expect(townFooter).toMatch(/<a[^>]*href="\/about\?state=AL&amp;city=Tuscaloosa#impact"[^>]*>Our aims<\/a>/)
})

it('subscribes to the town place cache instead of reading it once (#5166 review)', async () => {
  // No DOM test environment here, so the guard reads the source: the header fills ['place', id] after the footer first
  // draws, and a one-time getQueryData would leave the footer's links without the town until the next navigation.
  const { readFileSync } = await import('node:fs')
  const src = readFileSync(new URL('./SiteFooter.tsx', import.meta.url), 'utf8')
  expect(src).toMatch(/useSyncExternalStore\(\s*subscribe/)
  expect(src).toMatch(/getQueryCache\(\)\.subscribe/)
})

it('has no row of section links: the header is the menu (owner, 2026-12-25)', () => {
  expect(html).not.toContain('Explore CommunityOne')
  expect(html).not.toContain('Data Stories')
})
