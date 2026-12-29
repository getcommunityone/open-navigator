import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// "Back to the top" on Maps puts the keyboard on the header's home link (#5498). It used to take the first link in the
// header, which was the home link until the tag line strip above it got its Our mission link.
const page = readFileSync(new URL('./DataExplorerMatrixPage.tsx', import.meta.url), 'utf8')
const header = readFileSync(new URL('../components/SiteHeader.tsx', import.meta.url), 'utf8')

describe('Back to the top on Maps', () => {
  it('focuses the home link by its own name, not the first link in the header', () => {
    expect(page).toContain(`const TOP_FOCUS = 'header.site-header [data-testid="header-home-link"]'`)
    expect(page).toContain('document.querySelector<HTMLElement>(TOP_FOCUS)?.focus({ preventScroll: true })')
    expect(page).not.toContain("'header.site-header a, header.site-header button'")
  })

  it('names a link the header really has, which is no longer its first', () => {
    const home = header.indexOf('data-testid="header-home-link"')
    const mission = header.indexOf('data-testid="header-mission-link"')
    expect(home).toBeGreaterThan(-1)
    expect(mission).toBeGreaterThan(-1)
    expect(mission).toBeLessThan(home)
  })
})
