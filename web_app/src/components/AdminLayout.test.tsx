import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({ value: { user: null as null | { is_admin: boolean }, isLoading: false, login: () => {} } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

import AdminLayout from './AdminLayout'
import {
  ADMIN_APPLICATION_LINKS,
  ADMIN_BATCH_JOBS,
  ADMIN_DATA_REQUESTS,
  ADMIN_FACEBOOK_MEETINGS,
  ADMIN_GROUPS,
  ADMIN_JURISDICTION_QUALITY,
  ADMIN_LIGHTHOUSE_REPORT,
  ADMIN_MEETING_KINDS,
  ADMIN_NEWS_REFRESH,
  ADMIN_READ_REVIEW,
  ADMIN_STORY_QUALITY,
  ADMIN_WEBSITE_LOOKUP,
  adminPlace,
} from '../utils/adminPaths'

const render = () =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={['/admin/website-lookup']}>
      <AdminLayout />
    </MemoryRouter>,
  )

beforeEach(() => {
  auth.value = { user: null, isLoading: false, login: () => {} }
})

// #2778: someone not signed in gets sign-in choices (sign-in returns them here), not a bounce home.
it('offers sign-in when nobody is signed in', () => {
  const html = render()
  expect(html).toContain('Sign in to open the admin area')
  expect(html).toContain('Continue with Google')
})

it('tells a signed-in non-admin the area is for admins', () => {
  auth.value = { user: { is_admin: false }, isLoading: false, login: () => {} }
  expect(render()).toContain('This area is for site admins')
})

// #3487: four groups as tabs, the active group's pages as sub-tabs, one plain line per page.
describe('admin groups (#3487)', () => {
  const at = (path: string) => {
    auth.value = { user: { is_admin: true }, isLoading: false, login: () => {} }
    return renderToStaticMarkup(
      <MemoryRouter initialEntries={[path]}>
        <AdminLayout />
      </MemoryRouter>,
    )
  }
  it('shows the four groups and marks the one the page is in', () => {
    const html = at('/admin/facebook-meetings')
    for (const g of ['Runs', 'Review', 'Find by hand', 'Site data']) expect(html).toContain(`${g}</a>`)
    expect(html).toMatch(/aria-current="page" data-admin-group="find"/)
    expect(html).toContain('data-admin-pages=""')
    for (const p of ['Websites', 'Facebook meetings', 'News']) expect(html).toContain(`${p}</a>`)
    expect(html).toContain('one video at a time')
    expect(html).toContain('title="Rows go to bronze.bronze_manual_recording')
  })
  it('a group with one page has no sub-tab row, and a page’s sub-path stays in its group', () => {
    const html = at('/admin/batch-jobs/failures')
    expect(html).toMatch(/aria-current="page" data-admin-group="runs"/)
    expect(html).not.toContain('data-admin-pages=""')
  })
  it('every admin route is in exactly one group', () => {
    const routes = [ADMIN_BATCH_JOBS, ADMIN_READ_REVIEW, ADMIN_MEETING_KINDS, ADMIN_WEBSITE_LOOKUP, ADMIN_FACEBOOK_MEETINGS, ADMIN_NEWS_REFRESH, ADMIN_APPLICATION_LINKS, ADMIN_LIGHTHOUSE_REPORT, ADMIN_DATA_REQUESTS, ADMIN_JURISDICTION_QUALITY, ADMIN_STORY_QUALITY]
    const paths = ADMIN_GROUPS.flatMap((g) => g.pages.map((p) => p.path))
    expect([...paths].sort()).toEqual([...routes].sort())
    for (const r of routes) expect(adminPlace(r)?.page.path).toBe(r)
  })
})
