// @vitest-environment node
// The ways to the saved list (#5475): the Saved decisions section of Settings, which needs no account, and its link in
// the header's account menu. The reader here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SAVED_NOTE, SAVED_PATH } from '../lib/savedDecisions'

const auth = vi.hoisted(() => ({ user: null as null | Record<string, unknown> }))

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ user: auth.user, isAuthenticated: Boolean(auth.user), isLoading: false, refreshUser: vi.fn(), login: vi.fn(), logout: vi.fn() }),
}))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: <T,>(list: readonly T[]) => [...list] }))
// The close button reads the browser's history, which a server render doesn't have.
vi.mock('../components/PageClose', () => ({ usePageClose: () => ({ close: vi.fn(), label: 'Back' }), CloseButton: () => null, default: () => null }))
vi.mock('../components/AddressLookup', () => ({ default: () => null }))
vi.mock('../components/settings/SettingsFollowing', () => ({ default: () => null }))
vi.mock('../components/settings/DeleteAccountPanel', () => ({ default: () => null }))

import Settings from './Settings'

const render = (path: string) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <Settings />
      </MemoryRouter>
    </QueryClientProvider>,
  )

beforeEach(() => {
  auth.user = null
})

describe('Saved decisions in Settings (#5475)', () => {
  it('is at /settings?section=saved', () => {
    expect(SAVED_PATH).toBe('/settings?section=saved')
  })

  it('opens for a signed-out reader, with no request to sign in', () => {
    const html = render(SAVED_PATH)
    expect(html).toContain('data-testid="saved-decisions"')
    expect(html).toContain(SAVED_NOTE)
    expect(html).not.toContain('Please sign in')
  })

  it('still asks a signed-out reader to sign in for the account sections', () => {
    const html = render('/settings?section=account')
    expect(html).toContain('Please sign in to access your account settings.')
    expect(html).not.toContain('data-testid="saved-decisions"')
  })

  it('is a section of its own for a signed-in reader', () => {
    auth.user = { id: 1, email: 'reader@example.org', full_name: 'Test Reader', is_admin: false, state: '', county: '', city: '', school_board: '' }
    const html = render(SAVED_PATH)
    expect(html.match(/role="tab" aria-selected="true"[^>]*>([^<]+)</)?.[1].trim()).toBe('Saved decisions')
    expect(html).toContain('data-testid="saved-decisions"')
    // The account sections don't show the list.
    expect(render('/settings?section=account&tab=profile')).not.toContain('data-testid="saved-decisions"')
  })
})

describe('the account menu (#5475)', () => {
  const src = readFileSync(new URL('../components/SiteHeader.tsx', import.meta.url), 'utf8')
  const stayInformed = src.match(/const stayInformedSection = \([\s\S]*?\n {2}\)\n/)

  it('links to the saved list for every reader, signed in or out', () => {
    expect(stayInformed, 'stayInformedSection in SiteHeader.tsx').not.toBeNull()
    expect(stayInformed![0]).toContain('navigate(SAVED_PATH)')
    expect(stayInformed![0]).toMatch(/Saved decisions\{savedCount > 0/)
    // Both menus draw that section.
    expect(src.split('{stayInformedSection(').length - 1).toBe(2)
  })
})
