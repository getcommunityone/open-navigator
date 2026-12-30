/**
 * The way into the admin pages (#5467).
 *
 * An admin reaches `/admin` from the header's account menu: Settings, then the Admin section. Nothing tested that
 * section before, so a redesign of Settings could drop it and no check would fail. These tests hold it: an admin sees the
 * Admin tab and a card for each admin page, and nobody else does.
 */
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({ user: null as null | Record<string, unknown> }))

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: auth.user,
    isAuthenticated: Boolean(auth.user),
    isLoading: false,
    refreshUser: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
  }),
}))

vi.mock('../hooks/useOfferedProviders', () => ({
  useOfferedProviders: <T,>(list: readonly T[]) => [...list],
}))

// The close button reads the browser's history, which a server render doesn't have.
vi.mock('../components/PageClose', () => ({
  usePageClose: () => ({ close: vi.fn(), label: 'Back' }),
  CloseButton: () => null,
  default: () => null,
}))

vi.mock('../components/AddressLookup', () => ({ default: () => null }))
vi.mock('../components/settings/SettingsFollowing', () => ({ default: () => null }))
vi.mock('../components/settings/DeleteAccountPanel', () => ({ default: () => null }))

import Settings from './Settings'

const src = readFileSync(new URL('./Settings.tsx', import.meta.url), 'utf8')

const person = (is_admin: boolean) => ({
  id: 1,
  email: 'reader@example.org',
  full_name: 'Test Reader',
  is_admin,
  state: '',
  county: '',
  city: '',
  school_board: '',
})

const render = (path: string) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <Settings />
      </MemoryRouter>
    </QueryClientProvider>,
  )

/** The label of the section tab that is open. */
const openTab = (html: string) => html.match(/role="tab" aria-selected="true"[^>]*>([^<]+)</)?.[1]

/** The card titles an admin sees, as Settings.tsx draws them. */
const ADMIN_CARDS = [
  'Admin home',
  'Lighthouse report',
  'Batch jobs',
  'Application links',
  'Meeting kinds (not_government)',
  'Read review',
  'Data quality',
  'Story quality',
]

beforeEach(() => {
  auth.user = null
})

describe('Settings: the Admin section (#5467)', () => {
  it('an admin sees the Admin tab, and it opens from /settings?section=admin', () => {
    auth.user = person(true)
    const html = render('/settings?section=admin')
    expect(openTab(html)).toBe('Admin')
    expect(html).toContain('Operational tooling for pipelines and site ops')
  })

  it('an admin sees a card for each admin page', () => {
    auth.user = person(true)
    const html = render('/settings?section=admin')
    for (const title of ADMIN_CARDS) expect(html, title).toContain(`>${title}</span>`)
  })

  it('an admin still gets the Admin tab while on another section', () => {
    auth.user = person(true)
    const html = render('/settings?section=account&tab=profile')
    expect(openTab(html)).toBe('My account')
    expect(html).toMatch(/role="tab" aria-selected="false"[^>]*>Admin</)
  })

  it('a signed-in reader who is not an admin gets no Admin tab and no admin cards, even with the admin link', () => {
    auth.user = person(false)
    const html = render('/settings?section=admin')
    expect(openTab(html)).toBe('My account')
    expect(html).not.toMatch(/role="tab"[^>]*>Admin</)
    expect(html).not.toContain('Admin home')
    expect(html).not.toContain('Operational tooling')
  })

  it('a signed-out visitor gets none of it either', () => {
    const html = render('/settings?section=admin')
    expect(html).not.toMatch(/role="tab"[^>]*>Admin</)
    expect(html).not.toContain('Admin home')
  })

  it('each card opens its admin page: the paths come from adminPaths, not typed in', () => {
    const block = src.match(/\{section === 'admin' && isAdmin && \([\s\S]*?\n {14}\)\}/)
    expect(block, 'the admin block in Settings.tsx').not.toBeNull()
    const opened = [...block![0].matchAll(/linkCard\(\s*'[^']+',\s*'[^']+',\s*([A-Z_]+),?\s*\)/g)].map((m) => m[1])
    expect(opened).toEqual([
      'ADMIN_BASE',
      'ADMIN_LIGHTHOUSE_REPORT',
      'ADMIN_BATCH_JOBS',
      'ADMIN_APPLICATION_LINKS',
      'ADMIN_MEETING_KINDS',
      'ADMIN_READ_REVIEW',
      'ADMIN_JURISDICTION_QUALITY',
      'ADMIN_STORY_QUALITY',
    ])
  })

  // #5686: each card also closed the panel, which went back a page after the new one had opened, so every link in Settings
  // ended on the page the reader came from.
  it.each([
    ['admin', 'Data quality', '/admin/jurisdiction-quality'],
    ['admin', 'Story quality', '/admin/story-quality'],
    ['admin', 'Batch jobs', '/admin/batch-jobs'],
  ])('in %s, "%s" is a plain link to its page', (section, title, href) => {
    auth.user = person(true)
    const html = render(`/settings?section=${section}`)
    const card = html.match(/<a [^>]*>(?:(?!<\/a>).)*<\/a>/g)?.find((a) => a.includes(`>${title}</span>`))
    expect(card, title).toContain(`href="${href}"`)
  })

  it('no card in Settings closes the panel and opens a page in one press', () => {
    const card = src.slice(src.indexOf('const linkCard'), src.indexOf('const linkCard') + 1400)
    expect(card).toContain('replace')
    expect(card).not.toMatch(/handleClose\(|navigate\(/)
  })
})
