// The account menu, drawn (#6100). Owner, 2027-01-02: "i have said many many times we want sign in google at top", "we definately
// don't want scroll", and most of the top items aren't needed. Each redesign of the header had put sign-in back at the bottom.
// Don't change these checks without the owner's yes.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import AccountMenu, { ACCOUNT_MENU_CSS, SIGN_IN_ORDER, type AccountMenuProps } from './AccountMenu'

const draw = (props: Partial<AccountMenuProps> = {}) => {
  const nothing = () => undefined
  return renderToStaticMarkup(
    <AccountMenu
      user={null} providers={[...SIGN_IN_ORDER]} onSignIn={nothing} onSignOut={nothing} go={nothing} done={nothing}
      town="Testville, AL" onTown={nothing} savedCount={3} newslettersHref="/newsletters" talkHref="/what-people-say" {...props}
    />,
  )
}
/** The words between the tags. */
const words = (html: string) => [...`>${html}<`.matchAll(/>([^<]+)</g)].map((m) => m[1]).join('').split('&amp;').join('&').trim()
/** The words of each button and link, in the order they are drawn. */
const items = (html: string) => [...html.matchAll(/<(button|a)\b[^>]*>([\s\S]*?)<\/\1>/g)].map((m) => words(m[2]))
const MENUS = { 'signed out': draw(), 'signed in': draw({ user: {} }), admin: draw({ user: { is_admin: true } }) }

describe('the account menu (#6100)', () => {
  it('starts with Google sign-in, and nothing at all is drawn before it', () => {
    expect(SIGN_IN_ORDER[0]).toBe('google')
    const html = draw()
    expect(items(html).slice(0, 4)).toEqual(['Continue with Google', 'Facebook', 'GitHub', 'Hugging Face'])
    expect(words(html)).toMatch(/^Continue with Google/)
    expect(items(draw({ sound: { on: true, onToggle: () => undefined } }))[0]).toBe('Continue with Google')
  })

  it('keeps Google first whatever order the site lists its ways to sign in', () => {
    expect(items(draw({ providers: ['github', 'google'] })).slice(0, 2)).toEqual(['Continue with Google', 'GitHub'])
  })

  it('offers only what is set up on the site', () => {
    expect(draw({ providers: ['github'] })).not.toContain('Google')
    expect(items(draw({ providers: [] }))[0]).toBe('Change town (Testville, AL)')
  })

  it.each(Object.entries(MENUS))('%s: never repeats the header or the phone bar', (_, html) => {
    for (const name of ['Home', 'Feed', 'Reels', 'My Town', 'Maps', 'Search']) expect(items(html)).not.toContain(name)
  })

  it.each(Object.entries(MENUS))('%s: keeps the town, alerts, saved decisions, newsletters, mission and contact', (_, html) => {
    expect(items(html)).toEqual(expect.arrayContaining([
      'Change town (Testville, AL)', 'Your alerts', 'Saved (3)', 'Newsletter and alerts', 'Past newsletters', 'What people are talking about', 'Our mission', 'Chat & Contact',
    ]))
  })

  it('asks for a town when none is chosen, and counts no saved decisions when there are none', () => {
    expect(items(draw({ town: null, savedCount: 0 }))).toEqual(expect.arrayContaining(['Choose your town', 'Saved']))
  })

  it('signed in: the account first, Sign out last, and no way to sign in again', () => {
    const list = items(MENUS['signed in'])
    expect(list.slice(0, 2)).toEqual(['My Profile', 'Settings'])
    expect(list[list.length - 1]).toBe('Sign out')
    expect(MENUS['signed in']).not.toContain('Continue with')
  })

  it('shows the Databricks links to admins only (#5467)', () => {
    expect(items(MENUS.admin)).toEqual(expect.arrayContaining(['Databricks ↗', 'Databricks app ↗']))
    expect(MENUS['signed in']).not.toContain('Databricks')
    expect(MENUS['signed out']).not.toContain('Databricks')
  })

  it('has the story sound switch on a story only (#1017)', () => {
    expect(draw({ sound: { on: false, onToggle: () => undefined } })).toContain('role="switch" aria-checked="false"')
    expect(draw()).not.toContain('role="switch"')
  })
})

// No browser here, so the height is added up from the rows drawn and the heights in the stylesheet.
describe('the account menu needs no scroll bar (#6100)', () => {
  /** Rows one under another: each half of a pair is half a row. */
  const height = (html: string, row: number) => {
    const count = (re: RegExp) => (html.match(re) ?? []).length
    const pairs = count(/class="sh-dd-two"/g)
    const google = count(/class="sh-dd-google"/g) * 46
    const others = count(/class="sh-dd-others"/g) * (row + 6)
    return (count(/class="sh-dd-item"/g) - pairs) * row + google + others + count(/class="sh-dd-sep"/g) * 13 + 18
  }
  const sound = { on: true, onToggle: () => undefined }

  it.each([['signed out', draw({ sound })], ['signed in', draw({ user: {}, sound })], ['admin', draw({ user: { is_admin: true }, sound })]])(
    '%s: fits a small laptop (1366x768 with the browser’s own bars) and a phone',
    (_, html) => {
      expect(ACCOUNT_MENU_CSS).toContain('min-height: 36px')
      expect(ACCOUNT_MENU_CSS).toContain('@media (pointer: coarse) { .site-header .sh-dd-item, .site-header .sh-dd-other { min-height: 44px; } }')
      // 768 less about 140 for the browser; the menu starts 68 px down.
      expect(height(html, 36)).toBeLessThanOrEqual(768 - 140 - 68)
      // A 390x844 phone shows about 664 px of page; the bottom bar takes 57 more, except on a story, where it is hidden.
      expect(height(html, 44)).toBeLessThanOrEqual(664 - 68)
      expect(height(html.replace(/<button[^>]*role="switch"[\s\S]*?<\/button>/, ''), 44)).toBeLessThanOrEqual(664 - 68 - 57)
    },
  )

  it('can still be scrolled when the page is zoomed in, so no item is out of reach (#5512)', () => {
    expect(ACCOUNT_MENU_CSS).toContain('max-height: calc(100dvh - 68px - var(--phone-nav-height, 0px)); overflow-y: auto;')
  })
})
