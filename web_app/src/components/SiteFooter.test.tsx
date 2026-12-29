// Release review v1.0.0-rc.1 (2026-12-18): the footer links Take action, and names the About section (now Our mission) Our aims.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'

const saved = vi.hoisted(() => ({ state: null as string | null }))
vi.mock('../contexts/LocationContext', () => ({ useSavedState: () => saved.state }))

import SiteFooter from './SiteFooter'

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
})

it('names the place list All places and folds Topics into Data stories (#4588)', () => {
  expect(html).toContain('All places')
  expect(html).toContain('Data stories')
  expect(html).not.toContain('href="/browse-topics"')
})

it('links For researchers to /research, a sitemap route (#4762)', () => {
  expect(html).toMatch(/<a[^>]*href="\/research"[^>]*>For researchers<\/a>/)
})

it('has Donate only when the reader\'s town is in a state where we may ask (#5564, #4339)', () => {
  expect(html).not.toContain('footer-donate-link')
  saved.state = 'AL'
  const alabama = renderToStaticMarkup(
    <MemoryRouter>
      <SiteFooter />
    </MemoryRouter>,
  )
  saved.state = null
  expect(alabama).toMatch(/data-testid="footer-donate-link"[^>]*>Donate<\/a>/)
})
