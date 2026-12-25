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
  useTopicStories: () => ({ topics: [{ topic_id: 100018, query_id: 'homelessness-and-shelters' }], stories: [], live: [], pending: false, failed: false }),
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

describe('desktop and phone navigation parity (#4138, #5174)', () => {
  it('has the Your Town | National switch, How it works and Search, the same four on the phone bar (#5205)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/how-it-works?state=AL&city=Tuscaloosa')
    const q = '?state=AL&amp;city=Tuscaloosa'
    const expected = [
      ['Your Town', `/${q}#town`],
      ['National', `/${q}#national`],
      ['How it works', `/${q}#how-it-works`],
      ['Search', `/${q}#search`],
    ]

    const desktopNav = /<nav class="sh-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const desktopLinks = [...desktopNav.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].map((m) => [m[2], /href="([^"]+)"/.exec(m[1])![1]])
    expect(desktopLinks).toEqual(expected.slice(2))
    expect(html).not.toContain('Data Stories')
    expect(desktopNav.match(/aria-current="page"/g)).toHaveLength(1)

    const phoneBar = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const phoneLinks = [...phoneBar.matchAll(/<a ([^>]*)>[\s\S]*?<\/svg><span>([^<]+)<\/span><\/a>/g)].map((m) => [
      m[2],
      /href="([^"]+)"/.exec(m[1])![1],
    ])
    expect(phoneLinks).toEqual(expected)
    expect(phoneBar.match(/aria-current="page"/g)).toHaveLength(1)
    expect(html).not.toContain('Open search filters')
  })

  it('marks the visible brand home link current on / with the same outline mark as every page and a phone Home label (#5143)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/')
    expect(html).toMatch(/aria-current="page"[^>]*data-testid="header-home-link"|data-testid="header-home-link"[^>]*aria-current="page"/)
    expect(html).not.toContain('.sh-brand[aria-current=&quot;page&quot;] .sh-brand-badge')
    expect(html).toContain('class="sh-brand-phone-home"')
    expect(html).toContain('>Home</span>')
    const phoneBar = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    // Home is one page: the menu lights the section in view, here the country's.
    expect(phoneBar.match(/aria-current="page"/g)).toHaveLength(1)
  })

  it('labels the guest account button "Sign in / Register" rather than "Register/Login" (#5104, #5143)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/')
    expect(html).toContain('aria-label="Sign in / Register"')
    expect(html).toContain('>Sign in / Register</span>')
    expect(html).not.toContain('Register/Login')
  })
})

describe('story topic chip row (#4774, #5117, #5143)', () => {
  it('hides the redundant .sh-trend row whenever [data-story-bar] is present, not only on phones', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/stories/data-centers')
    expect(html).toContain('body:has([data-story-bar]) .site-header .sh-trend { display: none; }')
    expect(html).not.toMatch(/@media\s*\(max-width:\s*767px\)\s*\{\s*body:has\(\[data-story-bar\]\)/)
  })

  it('omits the duplicate .sh-trend row on /stories on both desktop and phone (#5143)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/stories?state=AL&city=Tuscaloosa')
    expect(html).not.toContain('aria-label="Trending topics"')
  })

  it('renders plain topic pill labels on topic drill-down pages with no trailing plus sign (#5117)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/browse-topics?state=AL&city=Tuscaloosa')
    expect(html).not.toContain('sh-pill-plus')
    expect(html).toContain('>Data centers</a>')
  })
})

describe('Search starts on the page’s topic (#5252)', () => {
  it('carries a topic page’s topic and place, and no topic elsewhere', async () => {
    SiteHeaderLazy = (await import('./SiteHeader')).default
    expect(render('/stories/homelessness-and-shelters?state=AL&city=Tuscaloosa')).toContain('href="/?topic_id=100018&amp;state=AL&amp;city=Tuscaloosa#search"')
    expect(render('/stories?state=AL')).toContain('href="/stories?state=AL#search"')
  })
})

describe('Search in the header and the phone bar glides to the page’s own section (#5277)', () => {
  const links = async (path: string) => {
    SiteHeaderLazy = (await import('./SiteHeader')).default
    const html = render(path)
    const desktop = /<nav class="sh-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const phone = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    return [
      /href="([^"]+)"[^>]*>Search</.exec(desktop)![1],
      /href="([^"]+)"(?:(?!href=)[\s\S])*?<span>Search<\/span>/.exec(phone)![1],
    ]
  }

  it.each([
    ['/stories', '/stories#search'],
    ['/stories?state=AL&q=zoning', '/stories?state=AL&amp;q=zoning#search'],
    ['/jurisdiction/tuscaloosa_0177256', '/jurisdiction/tuscaloosa_0177256#search'],
    ['/about', '/#search'],
    ['/decisions-map?state=AL&city=Tuscaloosa', '/?state=AL&amp;city=Tuscaloosa#search'],
    ['/stories/guns?state=AL', '/?state=AL#search'],
  ])('from %s', async (from, to) => {
    expect(await links(from)).toEqual([to, to])
  })
})
