/**
 * The header's way into Settings and the admin tools (#5467).
 *
 * An admin gets to `/admin` from the header: the account menu, then Settings, then the Admin section
 * (`pages/Settings.admin.test.tsx` holds that section). The same menu shows the Databricks links to admins only. A new
 * header design must keep both. This reads the source text, as `SiteHeader.profileMenu.test.ts` does; `AccountMenu.test.tsx` draws the menu.
 */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = readFileSync(new URL('./AccountMenu.tsx', import.meta.url), 'utf8')
const header = readFileSync(new URL('./SiteHeader.tsx', import.meta.url), 'utf8')

describe('SiteHeader account menu: Settings and admin (#5467)', () => {
  it('opens Settings, where an admin finds the Admin section', () => {
    expect(src).toContain("item('Settings', '/settings?section=account&tab=profile')")
  })

  it('shows the Databricks links to admins only', () => {
    const adminOnly = src.match(/\{user\?\.is_admin && \(([\s\S]*?)\n {6}\)\}/)
    expect(adminOnly, 'the user.is_admin block').not.toBeNull()
    expect(adminOnly![1]).toContain('DATABRICKS_WORKSPACE_URL')
    expect(adminOnly![1]).toContain('DATABRICKS_APP_URL')
    // Nowhere else: not in the signed-out menu, and not in the header itself.
    expect(src.replace(adminOnly![0], '').replace(/^import .*adminPaths'\n/m, '')).not.toContain('DATABRICKS_')
    expect(header).not.toContain('DATABRICKS_')
  })

  it('gives the menu the signed-in reader', () => {
    expect(header).toContain('user={isAuthenticated ? user : null}')
  })
})
