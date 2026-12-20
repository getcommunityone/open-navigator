import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import routes from '../data/seo/routes.json'
import { NEUTRAL_LINE } from '../utils/neutralLine'

const auth = { value: { isAuthenticated: false, isLoading: false, login: vi.fn() } }
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: <T,>(list: readonly T[]) => [...list] }))

import PartnersPage, {
  DATA_ACCESS_LINE,
  PARTNER_NOT_ENDORSEMENT_LINE,
  PARTNER_OFFER_EQUAL_LINE,
  PARTNERS_TITLE,
} from './PartnersPage'

function render(): string {
  return renderToStaticMarkup(
    <MemoryRouter>
      <PartnersPage />
    </MemoryRouter>,
  )
}

describe('PartnersPage (#4768)', () => {
  it('shows NEUTRAL_LINE, not an endorsement, and equal-offer wording', () => {
    auth.value = { isAuthenticated: false, isLoading: false, login: vi.fn() }
    const html = render()
    expect(html).toContain(PARTNERS_TITLE)
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).toContain(PARTNER_NOT_ENDORSEMENT_LINE)
    expect(html).toContain(PARTNER_OFFER_EQUAL_LINE)
    expect(html).toContain('data-neutral-line=""')
  })

  it('describes offers and how to start for researchers, local officials and legislatures', () => {
    auth.value = { isAuthenticated: false, isLoading: false, login: vi.fn() }
    const html = render()
    expect(html).toContain('Researchers')
    expect(html).toContain('Method review')
    expect(html).toContain('Verified profile')
    expect(html).toContain('Local officials')
    expect(html).toContain('Review of your place&#x27;s pages')
    expect(html).toContain('Legislatures')
    expect(html).toContain('Review of your bill pages')
    expect(html).toContain(DATA_ACCESS_LINE)
    expect(html).toContain('How to start:')
    expect(html).toContain('href="/chat"')
    expect(html).toContain('subject=Research%20partnership')
    expect(html).toContain('subject=Local%20official%20partnership')
    expect(html).toContain('subject=Legislature%20partnership')
  })

  it('uses the same equal-offer note in both Local officials and Legislatures sections', () => {
    auth.value = { isAuthenticated: false, isLoading: false, login: vi.fn() }
    const html = render()
    const officials = html.slice(html.indexOf('id="officials"'), html.indexOf('id="legislatures"'))
    const legislatures = html.slice(html.indexOf('id="legislatures"'), html.indexOf('id="api-key"'))
    expect(officials).toContain(DATA_ACCESS_LINE)
    expect(officials).toContain(PARTNER_OFFER_EQUAL_LINE)
    expect(legislatures).toContain(DATA_ACCESS_LINE)
    expect(legislatures).toContain(PARTNER_OFFER_EQUAL_LINE)
  })

  it('prompts sign-in before creating a key, and shows the key creation control when signed in', () => {
    auth.value = { isAuthenticated: false, isLoading: false, login: vi.fn() }
    const guestHtml = render()
    expect(guestHtml).toContain('Sign in to create a partner API key.')
    expect(guestHtml).toContain('Continue with Google')
    expect(guestHtml).not.toContain('Create API key')

    auth.value = { isAuthenticated: true, isLoading: false, login: vi.fn() }
    const signedInHtml = render()
    expect(signedInHtml).toContain('Create API key')
    expect(signedInHtml).toContain('Researcher')
    expect(signedInHtml).toContain('Local official')
    expect(signedInHtml).toContain('Legislature')
    expect(signedInHtml).toContain('SHA-256 hash')
    expect(signedInHtml).toContain('shown once')
  })

  it('is a public route in the sitemap', () => {
    const list = routes.routes as { path: string; sitemap?: boolean }[]
    expect(list.find((r) => r.path === '/partners')?.sitemap).toBe(true)
  })
})
