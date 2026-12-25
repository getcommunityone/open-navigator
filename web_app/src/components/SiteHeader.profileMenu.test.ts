import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// Top nav: the Your Town | National switch, How it works, Search and Sign in (owner, 2026-12-25, #5340); guest Sign in dropdown holds authentication only,
// and signed-in dropdown holds account controls only.
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader section menu (#5340)', () => {
  const nav = src.match(/<nav className="sh-nav"[\s\S]*?<\/nav>/)

  it('has How it works and Search only: Your Town and National are the switch, and there is no Data Stories or map link', () => {
    expect([...nav![0].matchAll(/\['([a-z-]+)', '([^']+)'\]/g)].map((m) => [m[1], m[2]])).toEqual([
      ['how-it-works', 'How it works'],
      ['search', 'Search'],
    ])
  })

  it('takes every item to its section of the one-page Home', () => {
    expect(nav![0]).toContain('href={sectionHref(section)}')
    expect(nav![0]).toContain('onClick={goSection(section)}')
    expect(src).toContain('`/${carried}#${section}`')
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
