// #2895: favorite places. The list comes only from the server; signed out the button asks the reader to sign in and
// nothing is stored; past 10 the server's limit message is shown.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  value: { isAuthenticated: false, isLoading: false, login: (() => {}) as (p: string, r?: string) => void },
}))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

const calls = vi.hoisted(() => ({ list: [] as { method: string; url: string; body?: unknown }[] }))
vi.mock('../lib/api', () => ({
  default: {
    get: vi.fn(async (url: string) => {
      calls.list.push({ method: 'GET', url })
      return { data: { places: [], limit: 10 } }
    }),
    post: vi.fn(async (url: string, body?: unknown) => {
      calls.list.push({ method: 'POST', url, body })
      return { data: body }
    }),
    delete: vi.fn(async (url: string) => {
      calls.list.push({ method: 'DELETE', url })
      return { data: null }
    }),
  },
}))

import SaveFavoritePlaceButton, { saveClickAction } from './SaveFavoritePlaceButton'
import { favoriteToLocation } from './LocationPickerDialog'
import {
  FAVORITE_LIMIT_MESSAGE,
  favoritePlacesKey,
  findFavorite,
  removeFavoritePlace,
  saveErrorMessage,
  saveFavoritePlace,
  type FavoritePlace,
} from '../lib/favoritePlaces'

const TESTVILLE: FavoritePlace = {
  jurisdiction_id: 'testville_city__0100001',
  name: 'Testville',
  state_code: 'AL',
  state: 'Alabama',
  created_at: '2026-12-15T00:00:00',
}

function render(ui: ReactElement, seed?: (qc: QueryClient) => void): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed?.(qc)
  return renderToStaticMarkup(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}

beforeEach(() => {
  auth.value = { isAuthenticated: false, isLoading: false, login: () => {} }
  calls.list.length = 0
})

describe('SaveFavoritePlaceButton', () => {
  it('signed out: shows Save, asks for nothing from the server', () => {
    const html = render(<SaveFavoritePlaceButton target={{ jurisdiction_id: TESTVILLE.jurisdiction_id }} name="Testville" />)
    expect(html).toContain('>Save<')
    expect(html).toContain('aria-label="Save Testville to your places"')
    expect(calls.list).toEqual([])
  })

  it('signed out: a click prompts sign-in; signed in: save or remove', () => {
    expect(saveClickAction(false, false)).toBe('prompt')
    expect(saveClickAction(false, true)).toBe('prompt')
    expect(saveClickAction(true, false)).toBe('save')
    expect(saveClickAction(true, true)).toBe('remove')
  })

  it('signed in, list still loading: the button waits (disabled), never guesses', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<SaveFavoritePlaceButton target={{ jurisdiction_id: TESTVILLE.jurisdiction_id }} name="Testville" />)
    expect(html).toContain('disabled')
  })

  it('signed in and saved: shows Saved', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(
      <SaveFavoritePlaceButton target={{ state_code: 'al', city: 'testville' }} name="Testville" />,
      (qc) => qc.setQueryData(favoritePlacesKey, { places: [TESTVILLE], limit: 10 }),
    )
    expect(html).toContain('>Saved<')
    expect(html).toContain('aria-pressed="true"')
  })

  it('no place: no button', () => {
    expect(render(<SaveFavoritePlaceButton target={null} />)).toBe('')
  })
})

describe('favorite places client', () => {
  it('saves by id or by state and city, removes by id', async () => {
    await saveFavoritePlace({ jurisdiction_id: 'a b' })
    await saveFavoritePlace({ state_code: 'AL', city: 'Testville' })
    await removeFavoritePlace('a b')
    expect(calls.list).toEqual([
      { method: 'POST', url: '/me/places', body: { jurisdiction_id: 'a b' } },
      { method: 'POST', url: '/me/places', body: { state_code: 'AL', city: 'Testville' } },
      { method: 'DELETE', url: '/me/places/a%20b' },
    ])
  })

  it('shows the server limit message past 10, and a plain retry line otherwise', () => {
    expect(saveErrorMessage({ response: { status: 422, data: { detail: FAVORITE_LIMIT_MESSAGE } } })).toBe(FAVORITE_LIMIT_MESSAGE)
    expect(saveErrorMessage({ response: { status: 500, data: {} } })).toBe("That didn't save. Please try again.")
    expect(saveErrorMessage(new Error('x'))).toBe("That didn't save. Please try again.")
  })

  it('finds a favorite by id or by the header place', () => {
    expect(findFavorite([TESTVILLE], { jurisdiction_id: TESTVILLE.jurisdiction_id })).toBe(TESTVILLE)
    expect(findFavorite([TESTVILLE], { state_code: 'AL', city: ' Testville ' })).toBe(TESTVILLE)
    expect(findFavorite([TESTVILLE], { state_code: 'GA', city: 'Testville' })).toBeNull()
    expect(findFavorite([TESTVILLE], null)).toBeNull()
  })

  it('a picked favorite applies like a town picked in the geocoder', () => {
    expect(favoriteToLocation(TESTVILLE)).toEqual({ address: 'Testville, AL', state: 'AL', county: '', city: 'Testville' })
  })
})
