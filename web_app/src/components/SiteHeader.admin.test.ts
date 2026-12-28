/**
 * The header's way into Settings and the admin tools (#5467).
 *
 * An admin gets to `/admin` from the header: the account menu, then Settings, then the Admin section
 * (`pages/Settings.admin.test.tsx` holds that section). The same menu shows the Databricks links to admins only. A new
 * header design must keep both. This reads the source text, as `SiteHeader.profileMenu.test.ts` does.
 */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')
const menu = src.match(/const accountLinks = \([\s\S]*?\n {4}\) : null\n/)

describe('SiteHeader account menu: Settings and admin (#5467)', () => {
  it('has the signed-in account menu', () => {
    expect(menu, 'accountLinks in SiteHeader.tsx').not.toBeNull()
  })

  it('opens Settings, where an admin finds the Admin section', () => {
    expect(menu![0]).toContain("navigate('/settings?section=account&tab=profile')")
    expect(menu![0]).toContain('>Settings</button>')
  })

  it('shows the Databricks links to admins only', () => {
    const adminOnly = menu![0].match(/\{user\.is_admin && \(([\s\S]*?)\n {8}\)\}/)
    expect(adminOnly, 'the user.is_admin block').not.toBeNull()
    expect(adminOnly![1]).toContain('href={DATABRICKS_WORKSPACE_URL}')
    expect(adminOnly![1]).toContain('href={DATABRICKS_APP_URL}')
    // Nowhere else in the header: not in the phone menu, not in the signed-out menu.
    const outside = src.replace(adminOnly![0], '').replace(/^import .*adminPaths'\n/m, '')
    expect(outside).not.toContain('DATABRICKS_')
  })

  it('draws the account menu for a signed-in reader', () => {
    expect((src.match(/\{accountLinks\(/g) ?? []).length).toBeGreaterThanOrEqual(1)
  })
})
