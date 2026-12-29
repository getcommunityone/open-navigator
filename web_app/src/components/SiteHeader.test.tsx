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

import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

/* ------------------------------------------------------------------ mocks */

const auth = vi.hoisted(() => ({ signedIn: false }))
vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ user: auth.signedIn ? { full_name: 'Test Reader', email: 'reader@example.org' } : null, isAuthenticated: auth.signedIn, login: vi.fn(), logout: vi.fn(), isLoading: false }),
}))

const saved = vi.hoisted(() => ({ location: null as object | null }))
vi.mock('../contexts/LocationContext', () => ({
  useLocation: () => ({ location: saved.location }),
  useSavedState: () => (saved.location as { state?: string } | null)?.state ?? null,
}))

const kept = vi.hoisted(() => ({ count: 0 }))
vi.mock('../lib/savedDecisions', async (original) => ({
  ...(await original<typeof import('../lib/savedDecisions')>()),
  useSavedDecisions: () => Array.from({ length: kept.count }, (_, i) => ({ id: String(i) })),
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
  it('is one menu of Home, Reels, My Town and Maps; the header has the search, the menu and a location button', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/how-it-works?state=AL&city=Tuscaloosa')
    const q = '?state=AL&amp;city=Tuscaloosa'
    const bar = /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    const links = [...bar.matchAll(/<a ([^>]*)>[\s\S]*?<\/svg><span>([^<]+)<\/span><\/a>/g)].map((m) => [m[2], /href="([^"]+)"/.exec(m[1])![1]])
    expect(links).toEqual([
      ['Home', `/${q}`],
      ['Reels', '/reels'],
      ['My Town', `/your-town${q}`],
      // Maps opens the map itself (#5505), the same page as every other "explore the map" link.
      ['Maps', '/data-explorer/map/us/2024/median_household_income'],
    ])
    const header = /<header[\s\S]*?<\/header>/.exec(html)![0]
    expect(header).toContain('class="sh-search"')
    expect(header).toContain('class="phone-nav"')
    expect(header).toContain('data-testid="header-change-location"')
    // The nonprofit line is not in the header, which stays on screen: Home draws it under the header (#5516).
    expect(header).not.toContain('nonpartisan navigator')
  })

  it('nothing sits above the logo, on any page, and the top row keeps clear of the edge of the screen (#5516)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    for (const path of ['/', '/maps', '/meetings/123']) {
      const html = render(path)
      expect(html).not.toContain('Our mission</a>')
      expect(html.slice(html.indexOf('</style>') + '</style>'.length)).toMatch(/^<div class="sh-top[ "]/)
    }
    const css = /<style>([\s\S]*?)<\/style>/.exec(render('/'))![1]
    expect(/\.site-header \.sh-top \{([^}]*)\}/.exec(css)![1]).toContain('padding: 10px 20px 0')
  })

  it('Saved is one tap away in the header, signed out too, and opens the saved list in the same tab (#5500)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const { SAVED_PATH } = await import('../lib/savedDecisions')
    for (const path of ['/', '/maps', '/meetings/123']) {
      const header = /<header[\s\S]*?<\/header>/.exec(render(path))![0]
      const link = /<a [^>]*data-testid="header-saved-link"[^>]*>[\s\S]*?<\/a>/.exec(header)![0]
      expect(link).toContain(`href="${SAVED_PATH.replace('&', '&amp;')}"`)
      expect(link).not.toContain('target="_blank"')
      // The word shown is inside the name a screen reader and voice control use (WCAG 2.5.3).
      expect(link).toContain('aria-label="Saved decisions"')
      expect(link).toContain('<span class="sh-saved-label">Saved</span>')
      // Beside the account button, and before it.
      const actions = /<div class="sh-actions">[\s\S]*$/.exec(header)![0]
      expect(actions.indexOf('header-saved-link')).toBeGreaterThan(-1)
      expect(actions.indexOf('header-saved-link')).toBeLessThan(actions.indexOf('aria-label="Sign in / Register"'))
    }
    expect(SAVED_PATH).toBe('/settings?section=saved')
  })

  it('on a phone Saved is the bookmark alone, a 44 px target', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const css = /<style>([\s\S]*?)<\/style>/.exec(render('/'))![1]
    const block = (query: string) => /^[^{]*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}/.exec(css.slice(css.lastIndexOf(query)))![1]
    const phone = block('@media (max-width: 639px)')
    expect(phone).toContain('.site-header .sh-saved { width: 44px; min-height: 44px; padding: 0; }')
    expect(phone).toContain('.site-header .sh-saved-label { display: none; }')
    // Little padding under the 44 px buttons, room above them, and the account button matches.
    expect(phone).toContain('.site-header .sh-top-home { padding-top: 8px; padding-bottom: 8px; }')
    expect(phone).toContain('.site-header .sh-top-home .sh-account-login { width: 44px; min-height: 44px; }')
  })

  it('beside a search box Saved shows only from 1024 px, so the box keeps its width; Home always has it', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const css = /<style>([\s\S]*?)<\/style>/.exec(render('/'))![1]
    // The one rule that hides the link: pages with a header search box (every page but Home), below 1024 px.
    const hides = [...css.matchAll(/([^{}]*\.sh-saved[^{}]*)\{[^}]*display:\s*none/g)].map((m) => m[1].trim())
    expect(hides).toEqual([
      '.site-header .sh-saved-label',
      '.site-header .sh-top:not(.sh-top-home) .sh-saved',
      // Only the word: the bookmark and its count stay (#5564).
      '.site-header .sh-top:not(.sh-top-home) :is(.sh-saved-label, .sh-account-label)',
    ])
    const at = css.lastIndexOf('.site-header .sh-top:not(.sh-top-home) .sh-saved { display: none; }')
    expect(css.slice(0, at).trimEnd().endsWith('@media (max-width: 1023px) {')).toBe(true)
    // Home's row is the one without a search box.
    expect(/<div class="sh-top sh-top-home">/.test(render('/'))).toBe(true)
    expect(render('/maps')).toContain('<div class="sh-top">')
    expect(render('/maps')).not.toContain('<div class="sh-top sh-top-home">')
  })

  it('a narrow signed-in phone gives up the site\'s name for the bell, Saved and the profile button', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const css = /<style>([\s\S]*?)<\/style>/.exec(render('/'))![1]
    expect(css).toMatch(/@media \(max-width: 399px\) \{\s*\.site-header \.sh-top-home:has\(\.sh-bell\) \.sh-brand-text \{ display: none; \}\s*\}/)
  })

  it('Saved is marked as the current page on the saved list, and only there', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const link = (path: string) => /<a [^>]*data-testid="header-saved-link"[^>]*>/.exec(render(path))![0]
    expect(link('/settings?section=saved')).toContain('aria-current="page"')
    expect(link('/settings')).not.toContain('aria-current')
    expect(link('/')).not.toContain('aria-current')
  })

  it('the account menu keeps its Saved decisions item', async () => {
    const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')
    expect(src).toContain('navigate(SAVED_PATH) }}>Saved decisions</button>')
  })

  it('Saved says how many are kept, on screen and in its name; none shows no number (#5564)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const link = () => /<a [^>]*data-testid="header-saved-link"[^>]*>[\s\S]*?<\/a>/.exec(render('/'))![0]
    expect(link()).not.toContain('header-saved-count')
    expect(link()).toContain('aria-label="Saved decisions"')
    kept.count = 2
    try {
      expect(link()).toContain('aria-label="Saved decisions, 2"')
      expect(link()).toMatch(/data-testid="header-saved-count" aria-hidden="true">2<\/span>/)
    } finally {
      kept.count = 0
    }
  })

  it('Sign in is quiet words with a 44 px target, not a dark button (#5564)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const html = render('/')
    const css = /<style>([\s\S]*?)<\/style>/.exec(html)![1]
    const rule = /\.site-header \.sh-account-login \{([^}]*)\}/.exec(css)![1]
    expect(rule).toContain('background: transparent')
    expect(rule).toContain('min-height: 44px')
    expect(html).not.toContain('sh-btn-solid')
  })

  it('Donate is in the header for everyone: our own form where we may ask, PayPal elsewhere (#5564, #5572)', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } = await import('./actions/DollarAsk')
    const link = () => /<a [^>]*data-testid="header-donate-link"[^>]*>/.exec(render('/'))?.[0]
    expect(link()).toContain(`href="${PAYPAL_DONATE_URL}"`)
    try {
      saved.location = { state: 'GA', city: 'Exampleton' }
      expect(link()).toContain(`href="${PAYPAL_DONATE_URL}"`)
      saved.location = { state: 'AL', city: 'Exampleton' }
      expect(link()).toContain(`href="${ZEFFY_FORM_URL}"`)
      expect(link()).toContain('rel="noopener noreferrer"')
    } finally {
      saved.location = null
    }
  })

  it('home has no header topic row: there is no map for a chip to switch', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    expect(render('/')).not.toContain('class="sh-trend"')
  })
})

describe('the search box on home (#5484)', () => {
  it('is left out of the header there: home draws the same box in the band at the top of the page', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const header = /<header[\s\S]*?<\/header>/.exec(render('/'))![0]
    expect(header).not.toContain('class="sh-search"')
    expect(header).toContain('data-testid="header-no-search"')
    // With the box gone a phone has room for the site's name beside the badge.
    expect(header).toContain('class="sh-top sh-top-home"')
    expect(header).toContain('.site-header .sh-top-home .sh-brand-text { display: block; }')
  })

  it('stays in the header on every other page, a place or a search in the address or not', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    for (const path of ['/reels', '/your-town', '/maps', '/search?q=zoning', '/how-it-works', '/stories/data-centers', '/jurisdiction/testville_0100001']) {
      const header = /<header[\s\S]*?<\/header>/.exec(render(path))![0]
      expect(header, path).toContain('class="sh-search"')
      expect(header, path).not.toContain('data-testid="header-no-search"')
      expect(header, path).toContain('class="sh-top"')
    }
  })

  it('is left out on home with a place or a section in the address too', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    for (const path of ['/?state=AL&city=Testville', '/?scope=national', '/#how-it-works']) {
      expect(/<header[\s\S]*?<\/header>/.exec(render(path))![0], path).not.toContain('class="sh-search"')
    }
  })

  it('is in the header on home for a signed-in reader with a town: their home opens on the feed, with no picture card (#5532)', async () => {
    SiteHeaderLazy = (await import('./SiteHeader')).default
    const header = () => /<header[\s\S]*?<\/header>/.exec(render('/'))![0]
    saved.location = { state: 'AL', city: 'Testville', county: '' }
    expect(header(), 'a town, signed out').not.toContain('class="sh-search"')
    auth.signedIn = true
    expect(header(), 'a town, signed in').toContain('class="sh-search"')
    expect(header()).toContain('class="sh-top"')
    saved.location = null
    expect(header(), 'signed in, no town').not.toContain('class="sh-search"')
    auth.signedIn = false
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

describe('My Town on another town’s page (#5385, #5524)', () => {
  it('goes to the town it names when the reader has none, and to the reader’s own when they do', async () => {
    const mod = await import('./SiteHeader')
    SiteHeaderLazy = mod.default
    const qc = new QueryClient()
    qc.setQueryData(['place', 't_9'], { jurisdiction_id: 't_9', name: 'Otherville', state_code: 'GA', jurisdiction_type: 'city' })
    const bar = () => {
      const html = renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={['/jurisdiction/t_9']}>
            <SiteHeaderLazy />
          </MemoryRouter>
        </QueryClientProvider>,
      )
      return /<nav class="phone-nav"[\s\S]*?<\/nav>/.exec(html)![0]
    }
    const phoneBar = bar()
    expect(phoneBar).toContain('href="/your-town?state=GA&amp;city=Otherville"')
    expect(phoneBar).toContain('href="/data-explorer/map/us/2024/median_household_income"')
    expect(phoneBar).not.toContain('href="/maps"')
    saved.location = { state: 'AL', city: 'Testville', county: '' }
    expect(bar()).toContain('href="/your-town"')
    // Maps opens on the saved town's own state, whatever place the page is about (#5597).
    expect(bar()).toContain('href="/data-explorer/map/us/2024/median_household_income?state=AL"')
    saved.location = null
  })
})

describe('the search box on a story page (#5252)', () => {
  it('keeps the place the story is told for, and the whole country without one', async () => {
    SiteHeaderLazy = (await import('./SiteHeader')).default
    expect(render('/stories/guns?state=AL&city=Testville')).toContain('aria-label="Search Testville"')
    expect(render('/stories/guns')).toContain('aria-label="Search the whole country"')
  })
})
