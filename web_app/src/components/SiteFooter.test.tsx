// Release review v1.0.0-rc.1 (2026-12-18): the footer links Take action, and names the About section (now Our mission) Our aims.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'

const saved = vi.hoisted(() => ({ state: null as string | null }))
vi.mock('../contexts/LocationContext', () => ({ useSavedState: () => saved.state }))

import SiteFooter from './SiteFooter'
import { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from './actions/DollarAsk'

const html = renderToStaticMarkup(
  <MemoryRouter>
    <SiteFooter />
  </MemoryRouter>,
)

it('links Take action to /explore', () => {
  expect(html).toMatch(/<a[^>]*href="\/explore"[^>]*>Take action<\/a>/)
})

it('names the About section Our mission (owner, 2026-12-26), at #impact', () => {
  expect(html).toMatch(/<a[^>]*href="\/about#impact"[^>]*>Our mission<\/a>/)
  expect(html).not.toMatch(/>Our aims</)
  // One link opens that page, and How it works is off the site (#5845).
  expect(html).not.toMatch(/>About</)
  expect(html).not.toContain('How it works')
})

it('names the place list All places and folds Topics into Data stories (#4588)', () => {
  expect(html).toContain('All places')
  expect(html).toContain('Data stories')
  expect(html).not.toContain('href="/browse-topics"')
})

it('links For researchers to /research, a sitemap route (#4762)', () => {
  expect(html).toMatch(/<a[^>]*href="\/research"[^>]*>For researchers<\/a>/)
})

it('has Donate for everyone: our own form where we may ask, PayPal elsewhere (#5564, #5572)', () => {
  const donate = (page: string) => /<a [^>]*data-testid="footer-donate-link"[^>]*>Donate<\/a>/.exec(page)?.[0]
  expect(donate(html)).toContain(`href="${PAYPAL_DONATE_URL}"`)
  saved.state = 'AL'
  const alabama = renderToStaticMarkup(
    <MemoryRouter>
      <SiteFooter />
    </MemoryRouter>,
  )
  saved.state = null
  expect(donate(alabama)).toContain(`href="${ZEFFY_FORM_URL}"`)
})

it('is as wide as the page and the header (#5628)', async () => {
  const { readFileSync } = await import('node:fs')
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8')
  expect(html).toMatch(/max-width:1240px/)
  expect(read('./SiteHeader.tsx').match(/\.site-header \.sh-(top|trend) \{[^}]*max-width: 1240px/g)).toHaveLength(2)
  expect(read('../pages/HomeV9.tsx')).toMatch(/\.v9 \.v9-feed \{[^}]*max-width: 1240px/)
  expect(read('../pages/town/TownLayout.tsx')).toContain('max-w-[1240px]')
})
