import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// Top nav: the Your Town | National switch, Search and Sign in (owner, 2026-12-23, #5205); guest Sign in dropdown holds authentication only,
// and signed-in dropdown holds account controls only.
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader navItems approved target sitemap (#5104, #5143)', () => {
  const navMatch = src.match(/const navItems:[\s\S]*?\n {2}\]/)

  it('extracts the navItems block', () => {
    expect(navMatch).not.toBeNull()
  })

  it('has Search only: Your Town and National are the switch, and there is no Data Stories or map link', () => {
    expect([...navMatch![0].matchAll(/label: '([^']+)'/g)].map((m) => m[1])).toEqual(['Search'])
  })

  it('opens a page of its own from each link, never a home section', () => {
    expect(navMatch![0]).not.toContain('data-explorer')
    expect(navMatch![0]).toContain("href: searchHref('')")
    expect(navMatch![0]).not.toMatch(/[`']\/[^`']*#/)
  })
})

describe('SiteHeader account menu items A & E (#5104, #5143)', () => {
  it('keeps Explore and Chat & Contact out of the account dropdowns', () => {
    expect(src).not.toContain('dataExplorerSection')
    expect(src).not.toContain("navigate('/chat')")
    expect(src).not.toContain('Register/Login')
  })

  it('keeps Stay informed (alerts and newsletters) in the signed-in profile menu only, not the guest Sign in dropdown', () => {
    const body = src.match(/const stayInformedSection =[\s\S]*?\n {2}\)/)![0]
    expect(body).toContain('Past newsletters')
    expect(body).toContain('Newsletter and alerts')
    expect(body).toContain('navigate(ALERTS_PATH)')
    expect((src.match(/\{stayInformedSection\(/g) ?? []).length).toBe(1)
  })
})
