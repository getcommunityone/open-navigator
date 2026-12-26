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

  it('renders Data explorer under a separated section with active highlight and DATA_EXPLORER_ENTRY', () => {
    const secMatch = src.match(/const dataExplorerSection =[\s\S]*?\n {2}\)/)
    expect(secMatch).not.toBeNull()
    const body = secMatch![0]
    expect(body).toContain('style={menuSectionLabel}')
    expect(body).toContain("aria-current={onDataExplorer ? 'page' : undefined}")
    expect(body).toContain('navigate(DATA_EXPLORER_ENTRY)')
    expect(body).toContain('PLAIN_NAMES.explore')
    expect(body).not.toContain('Explore Now')
  })

  it('includes the Data explorer section in both signed-in and signed-out account dropdowns', () => {
    const uses = src.match(/\{dataExplorerSection\(/g) ?? []
    expect(uses.length).toBe(2)
  })
})

// #5385 (owner, 2026-12-25): home is one page, and the menu is its four sections. The drawn links are in SiteHeader.test.tsx.
describe('SiteHeader section links (#5385)', () => {
  const menu = src.match(/const phoneNav = \([\s\S]*?\n {2}\)\n/)

  it('are Feed, Reels, Your Town, Maps, How it works and Search, in that order, and nothing else', () => {
    expect(menu).not.toBeNull()
    expect([...menu![0].matchAll(/\['[a-z-]+', '([^']+)'\]/g)].map((m) => m[1])).toEqual(['Feed', 'Reels', 'Your Town', 'Maps', 'How it works', 'Search'])
  })

  it('each goes where the bottom bar does, and a town can be changed here', () => {
    expect(menu![0]).toContain('href={sectionHref(section)}')
    expect(menu![0]).toContain('Change town')
    expect(menu![0]).toContain('onClick={goSection(section)}')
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
