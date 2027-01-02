import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// The header's half of the account menu. What the menu holds, and in what order, is drawn in AccountMenu.test.tsx (#6100).
const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader account menu (#672, #6100)', () => {
  it('keeps the header to the logo, the search and the account: no navigation links', () => {
    expect(src).not.toContain('<nav className="sh-nav"')
    expect(src).toContain('<HeaderSearch ')
  })

  it('opens the one menu, signed in and signed out, and draws nothing of its own in it', () => {
    expect((src.match(/<AccountMenu\n/g) ?? []).length).toBe(1)
    expect((src.match(/^ +\{accountMenu\}$/gm) ?? []).length).toBe(2)
    expect(src).not.toContain('sh-dd-')
    expect(src).toContain('{HEADER_CSS + ACCOUNT_MENU_CSS}')
  })

  it('carries the place in the address to what people are talking about (#5567)', () => {
    expect(src).toContain('talkHref={`/what-people-say${carriedQuery()}`}')
  })

  it('changes the town from the menu, and names the one chosen (#5628)', () => {
    expect(src).toContain('town={ownTown(readerPlace) ? townLabel(readerPlace) : null}')
    expect(src).toContain('onTown={openPicker}')
  })
})
