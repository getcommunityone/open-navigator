import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #672: Per owner clarification, Data explorer belongs in its own separated section of the
// profile/account menu (signed in or out), not in the main header nav, with an active state
// under /data-explorer and the label "Data explorer".
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader profile menu Data explorer section (#672)', () => {
  it('keeps Data explorer out of the main header navItems', () => {
    const navMatch = src.match(/const navItems:[\s\S]*?\n {2}\]/)
    expect(navMatch).not.toBeNull()
    expect(navMatch![0]).not.toMatch(/data[\s-]?explorer/i)
  })

  it('renders Data explorer under a separated section with active highlight and DATA_EXPLORER_ENTRY', () => {
    const secMatch = src.match(/const dataExplorerSection =[\s\S]*?\n {2}\)/)
    expect(secMatch).not.toBeNull()
    const body = secMatch![0]
    expect(body).toContain('style={menuSectionLabel}')
    expect(body).toContain("aria-current={onDataExplorer ? 'page' : undefined}")
    expect(body).toContain('navigate(DATA_EXPLORER_ENTRY)')
    expect(body).toContain('Data explorer')
    expect(body).not.toContain('Explore Now')
  })

  it('includes the Data explorer section in both signed-in and signed-out account dropdowns', () => {
    const uses = src.match(/\{dataExplorerSection\(/g) ?? []
    expect(uses.length).toBe(2)
  })
})

describe('SiteHeader navItems task labels (#2651)', () => {
  // Pull out just the navItems array block so assertions are precise.
  const navMatch = src.match(/const navItems:[\s\S]*?\n {2}\]/)

  it('extracts the navItems block', () => {
    expect(navMatch).not.toBeNull()
  })

  it('labels the places item "Your town" (task-named, not "Places" or "My Places")', () => {
    expect(navMatch![0]).toContain("label: 'Your town'")
    expect(navMatch![0]).not.toMatch(/label: ['"]My Places['"]/i)
    expect(navMatch![0]).not.toMatch(/label: ['"]Places['"]/i)
  })

  it('labels the stories item "Data stories" (sentence case, not Title Case)', () => {
    expect(navMatch![0]).toContain("label: 'Data stories'")
    expect(navMatch![0]).not.toContain("label: 'Data Stories'")
  })

  it('labels the how item "How it works" (sentence case, not Title Case)', () => {
    expect(navMatch![0]).toContain("label: 'How it works'")
    expect(navMatch![0]).not.toContain("label: 'How It Works'")
  })

  it('opens a page of its own from each link, never a home section (#4138)', () => {
    expect(navMatch![0]).toContain('href: `/stories${carried}`')
    expect(navMatch![0]).toContain('href: `/your-town${carried}`')
    expect(navMatch![0]).toContain("href: '/how-it-works'")
    expect(navMatch![0]).not.toContain('goSection')
    expect(navMatch![0]).not.toMatch(/[`']\/[^`']*#/)
  })
})

describe('SiteHeader newsletter and alert links (#4130)', () => {
  it('lists both in the signed-in and signed-out account menus', () => {
    const body = src.match(/const stayInformedSection =[\s\S]*?\n {2}\)/)![0]
    expect(body).toContain('Past newsletters')
    expect(body).toContain('Newsletter and alerts')
    expect((src.match(/\{stayInformedSection\(/g) ?? []).length).toBe(2)
  })
})
