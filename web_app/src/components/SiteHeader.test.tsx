/**
 * SiteHeader rendering tests (#3287).
 *
 * Verifies:
 *  - The circular C1 badge is part of the brand on BOTH desktop and mobile
 *    (no .sh-brand-icon hide rule in the injected CSS; badge div has no
 *    sh-brand-icon class that would cause it to disappear at ≥640 px).
 *  - Wordmark reads "CommunityOne" / "Navigator", never "Open Navigator" (owner, #4244).
 *  - No hamburger (Bars3-style three-line) button is rendered in SiteHeader
 *    at any breakpoint — the account dropdown button is the mobile nav entry
 *    point, not a separate hamburger.
 */

import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

/* ------------------------------------------------------------------ mocks */

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ user: null, isAuthenticated: false, login: vi.fn(), logout: vi.fn(), isLoading: false }),
}))

vi.mock('../contexts/LocationContext', () => ({
  useLocation: () => ({ location: null }),
}))

vi.mock('../hooks/useHotTopics', () => ({
  useHotTopics: () => ({ pills: [], yoy: null, pending: false, failed: false }),
}))

vi.mock('../hooks/useTopicStories', () => ({
  useTopicStories: () => ({ topics: undefined, stories: [], live: [], pending: false, failed: false }),
}))

vi.mock('../hooks/usePrefersReducedMotion', () => ({
  usePrefersReducedMotion: () => false,
  default: () => false,
}))

vi.mock('../hooks/usePlacePick', () => ({
  usePlacePick: () => vi.fn(),
  PLACE_PICK_STATE: '__place_pick',
}))

vi.mock('./LocationPickerDialog', () => ({
  default: () => null,
}))

vi.mock('./HeaderPlaceScope', () => ({
  default: () => null,
}))

/* --------------------------------------------------------------- helpers */

const render = (path = '/') =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <SiteHeaderLazy />
      </MemoryRouter>
    </QueryClientProvider>,
  )

// Lazy import AFTER mocks are hoisted.
let SiteHeaderLazy: typeof import('./SiteHeader').default

/* --------------------------------------------------------------- tests */

describe('SiteHeader brand logo (#3287)', () => {
  it('the injected CSS does not hide .sh-brand-icon on desktop', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render()
    // No media query that hides the badge at wide widths.
    expect(html).not.toContain('sh-brand-icon')
  })

  it('renders C1 badge ("C1" text) in the brand link on desktop route', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render()
    // The circular badge contains the text "C1".
    expect(html).toContain('>C1<')
  })

  it('wordmark reads "CommunityOne" over "Navigator", never "Open Navigator" (#4244)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render()
    expect(html).toMatch(/>CommunityOne<\/div>\s*<div class="sh-brand-sub"[^>]*>Navigator</)
    expect(html).not.toContain('Open Navigator')
    expect(html).not.toContain('by CommunityOne')
  })

  it('home link aria-label starts with the visible C1 mark (#4392, WCAG 2.5.3)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render()
    expect(html).toContain('aria-label="C1, CommunityOne Navigator home"')
  })

  it('no three-line hamburger button (Bars3Icon) exists in SiteHeader', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render()
    // SiteHeader has no hamburger / Bars3 icon.  Mobile nav lives in the
    // account dropdown (UserRound icon), not a separate hamburger toggle.
    expect(html).not.toContain('aria-label="Toggle menu"')
    expect(html).not.toContain('Toggle menu')
  })
})

describe('the menu (#5385)', () => {
  it('has Feed | Reels | Your Town | Maps, How it works and Search; the phone bar leaves How it works to the account menu', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/how-it-works?state=AL&city=Tuscaloosa')
    const q = '?state=AL&amp;city=Tuscaloosa'
    const expected = [
      ['Feed', `/${q}`],
      ['Reels', '/reels'],
      ['Your Town', `/your-town${q}`],
      ['Maps', '/maps'],
      ['How it works', `/${q}#how-it-works`],
      ['Search', `/${q}#search`],
    ]
    const desktopNav = /<nav class="sh-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const desktopLinks = [...desktopNav.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].map((m) => [m[2], /href="([^"]+)"/.exec(m[1])![1]])
    expect(desktopLinks).toEqual(expected.slice(4))
    const phoneBar = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const phoneLinks = [...phoneBar.matchAll(/<a ([^>]*)>[\s\S]*?<\/svg><span>([^<]+)<\/span><\/a>/g)].map((m) => [
      m[2],
      /href="([^"]+)"/.exec(m[1])![1],
    ])
    expect(phoneLinks).toEqual(expected.filter(([label]) => label !== 'How it works'))
    expect(phoneBar.match(/aria-current="page"/g)).toBeNull()
    expect(html).not.toContain('Open search filters')
  })

  it('home has no header topic row: there is no map for a chip to switch', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    expect(render('/')).not.toContain('class="sh-trend"')
  })
})

describe('story topic chip row (#4774)', () => {
  it('hides the redundant .sh-trend row whenever [data-story-bar] is present, not only on phones', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/stories/data-centers')
    expect(html).toContain('body:has([data-story-bar]) .site-header .sh-trend { display: none; }')
    expect(html).not.toMatch(/@media\s*\(max-width:\s*767px\)\s*\{\s*body:has\(\[data-story-bar\]\)/)
  })
})

describe('Your Town on another town’s page (#5385)', () => {
  it('goes to the town it names, not the saved one', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const qc = new QueryClient()
    qc.setQueryData(['place', 't_9'], { jurisdiction_id: 't_9', name: 'Otherville', state_code: 'GA', jurisdiction_type: 'city' })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/jurisdiction/t_9']}>
          <SiteHeaderLazy />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    const phoneBar = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    expect(phoneBar).toContain('href="/your-town?state=GA&amp;city=Otherville"')
    expect(phoneBar).toContain('href="/maps"')
  })
})
