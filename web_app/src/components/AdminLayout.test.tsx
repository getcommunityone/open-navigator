import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({ value: { user: null as null | { is_admin: boolean }, isLoading: false, login: () => {} } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

import AdminLayout from './AdminLayout'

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
