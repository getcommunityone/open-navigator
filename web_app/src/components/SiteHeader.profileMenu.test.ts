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
