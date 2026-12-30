import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #672: Per owner clarification, Data explorer belongs in its own separated section of the
// profile/account menu (signed in or out), not in the main header nav, with an active state
// under /data-explorer and the label "Data explorer".
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader profile menu Data explorer section (#672)', () => {
  it('keeps the header to the logo, the search and the account: no navigation links', () => {
    expect(src).not.toContain('<nav className="sh-nav"')
    expect(src).toContain('<HeaderSearch ')
  })

  it('renders Data explorer under a separated section with active highlight, opening the map the header’s Maps does', () => {
    const secMatch = src.match(/const dataExplorerSection =[\s\S]*?\n {2}\)/)
    expect(secMatch).not.toBeNull()
    const body = secMatch![0]
    expect(body).toContain('style={menuSectionLabel}')
    expect(body).toContain("aria-current={onDataExplorer ? 'page' : undefined}")
    expect(body).toContain('navigate(mapsEntryHref(savedLocation))')
    expect(body).toContain('PLAIN_NAMES.explore')
    expect(body).not.toContain('Explore Now')
    // #5567: the place in the address goes with the reader (CLAUDE.md, filters carry over).
    expect(body).toContain('navigate(`/what-people-say${carriedQuery()}`)')
  })

  it('includes the Data explorer section in both signed-in and signed-out account dropdowns', () => {
    const uses = src.match(/\{dataExplorerSection\(/g) ?? []
    expect(uses.length).toBe(2)
  })
})

// #5385 (owner, 2026-12-25): home is one page, and the menu is its four sections. The drawn links are in SiteHeader.test.tsx.
describe('SiteHeader section links (#5385)', () => {
  const menu = src.match(/const phoneNav = \([\s\S]*?\n {2}\)\n/)

  it('are Feed, Reels, My Town, Maps, How it works and Search, in that order, and nothing else', () => {
    expect(menu).not.toBeNull()
    expect([...menu![0].matchAll(/\['[a-z-]+', '?([^']+?)'?\]/g)].map((m) => m[1])).toEqual(['Home', 'Reels', 'townName', 'Maps', 'How it works', 'Search'])
  })

  it('each goes where the bottom bar does, and a town can be changed here', () => {
    expect(menu![0]).toContain('href={sectionHref(section)}')
    expect(menu![0]).toContain('Change town')
    expect(menu![0]).toContain('onClick={goSection(section)}')
  })
})

// #5512: #5451 dropped the links' style rule, so they fell back to inline and "Your Town" (now My Town) and "How it works" broke
// across two lines. The menu opens on a click, so these read the source; the drawn check is in the PR's review.
describe('SiteHeader section links stay whole (#5512)', () => {
  const menu = src.match(/const phoneNav = \([\s\S]*?\n {2}\)\n/)

  it('lays the six links out in two columns as wide as their names, and never breaks a name', () => {
    expect(src).toMatch(/\n\.site-header \.sh-dd-navs \{ display: grid; grid-template-columns: auto auto; justify-content: start; \}\n/)
    expect(src).toMatch(/\n\.site-header \.sh-dd-nav \{ white-space: nowrap; \}\n/)
  })

  it('holds the six links, and only them, in that grid', () => {
    const grid = menu![0].match(/<div className="sh-dd-navs">([\s\S]*?)\n {6}<\/div>/)
    expect(grid).not.toBeNull()
    expect([...grid![1].matchAll(/\['[a-z-]+', '?([^']+?)'?\]/g)].map((m) => m[1])).toEqual(['Home', 'Reels', 'townName', 'Maps', 'How it works', 'Search'])
    expect(grid![1]).toContain('className="sh-dd-nav"')
    expect(grid![1]).not.toContain('Change town')
  })

  it('leaves the size to the grid: the link takes neither display nor a full width from the menu button style', () => {
    const style = menu![0].match(/className="sh-dd-nav"[\s\S]*?style=\{\{([^}]*)\}\}/)
    expect(style).not.toBeNull()
    expect(style![1]).toContain('...menuBtn')
    expect(style![1]).toContain('display: undefined')
    expect(style![1]).toContain('width: undefined')
  })

  it('keeps the menu button style a full-width block for every other item', () => {
    const btn = src.match(/const menuBtn: CSSProperties = \{[\s\S]*?\n\}/)![0]
    expect(btn).toContain("display: 'block'")
    expect(btn).toContain("width: '100%'")
  })
})

// #5512: on a short phone the menu ran under the bottom bar, and the header does not scroll, so its last items
// could not be reached. The menu now stops above the bar and scrolls inside itself.
describe('SiteHeader account menu fits the screen (#5512)', () => {
  it('stops above the bottom of the screen and the phone bar, and scrolls inside itself', () => {
    expect(src).toMatch(
      /\n\.site-header \.sh-dd-menu \{ max-height: calc\(100dvh - 68px - var\(--phone-nav-height, 0px\)\); overflow-y: auto; overscroll-behavior: contain; \}\n/,
    )
  })

  it('is the rule for both menus, signed in and signed out', () => {
    expect((src.match(/\{showLoginMenu && \(\s*<div className="sh-dd-menu" style=\{\{ position: 'absolute'/g) ?? []).length).toBe(2)
  })
})

describe('SiteHeader newsletter and alert links (#4130)', () => {
  it('lists both in the signed-in and signed-out account menus', () => {
    const body = src.match(/const stayInformedSection =[\s\S]*?\n {2}\)/)![0]
    expect(body).toContain('Past newsletters')
    expect(body).toContain('Newsletter and alerts')
    expect(body).toContain('navigate(ALERTS_PATH)')
    expect((src.match(/\{stayInformedSection\(/g) ?? []).length).toBe(2)
  })
})
