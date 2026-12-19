// #3542: the sign-in token goes only to routes that read the user, so every other call can be shared in the
// server's response cache (which skips any request with an Authorization header).
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

type Sent = { url: string; headers: Headers }
const sent: Sent[] = []
const removed: string[] = []
let api: typeof import('./api').default
let needsAuth: typeof import('./api').needsAuth
let AUTH_PATH_PREFIXES: typeof import('./api').AUTH_PATH_PREFIXES

beforeAll(async () => {
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => (k === 'auth_token' ? 'header.payload.signature' : null),
    removeItem: (k: string) => removed.push(k),
  })
  vi.stubGlobal('location', { origin: 'https://navigator.example' })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string | URL, init: RequestInit = {}) => {
      const url = String(input)
      sent.push({ url, headers: new Headers(init.headers) })
      const status = url.includes('/unauthorized') ? 401 : 200
      return new Response('{}', { status, headers: { 'content-type': 'application/json' } })
    }),
  )
  ;({ default: api, needsAuth, AUTH_PATH_PREFIXES } = await import('./api'))
})

afterEach(() => {
  sent.length = 0
  removed.length = 0
})

describe('needsAuth', () => {
  it('lists every route family in api/ that reads the signed-in user', () => {
    expect([...AUTH_PATH_PREFIXES].sort()).toEqual(
      [
        '/admin',
        '/alerts',
        '/auth',
        '/batch-jobs',
        '/chat',
        '/contact',
        '/data-requests',
        '/deployments',
        '/donations',
        '/feed',
        '/follows',
        '/me',
        '/partners',
        '/people/claim',
        '/people/comments',
        '/social',
      ].sort(),
    )
  })

  it.each([
    '/api/auth/me',
    '/api/auth/profile',
    '/api/feed/config',
    '/api/social/following/status?org_ids=1',
    '/api/alerts/proximity',
    '/api/people/claim',
    '/api/people/claim/12/edits',
    '/api/people/comments/pc-1/claim',
    '/api/people/comments/claims/7',
    '/api/admin/website-lookup/summary',
    '/api/admin/meeting-kind-reviews',
    '/api/chat/meetings',
    '/api/batch-jobs/sources',
    '/api/batch-jobs',
    '/api/deployments/',
    '/api/data-requests',
    '/api/donations/config',
    '/api/contact/submit',
    '/api/me/email-prefs',
    '/api/partners/api-key',
    'https://navigator.example/api/auth/me',
  ])('sends the token to %s', (path) => {
    expect(needsAuth(path)).toBe(true)
  })

  it.each([
    '/api/search/',
    '/api/topics/housing',
    '/api/people/12',
    '/api/people',
    '/api/data-centers/application-links',
    '/api/administrations', // a prefix match stops at a path segment
    '/api/feedback',
    '/api/socials',
    '/api',
    '/auth/me', // not under the API root
    'https://elsewhere.example/api/auth/me', // never to another host
  ])('keeps the token off %s', (path) => {
    expect(needsAuth(path)).toBe(false)
  })
})

describe('the client sends Authorization only where needsAuth says', () => {
  it('adds the token to a route that reads the user', async () => {
    await api.get('/auth/me')
    expect(sent[0].headers.get('Authorization')).toBe('Bearer header.payload.signature')
  })

  it('leaves it off a public route, so the answer can be shared from the cache', async () => {
    await api.get('/topics/housing')
    expect(sent[0].headers.get('Authorization')).toBeNull()
  })

  it('a 401 from a public route (sent without the token) does not sign the reader out', async () => {
    await expect(api.get('/topics/unauthorized')).rejects.toBeTruthy()
    expect(removed).not.toContain('auth_token')
  })

  it('a 401 from a route that got the token drops the token', async () => {
    await expect(api.get('/auth/unauthorized')).rejects.toBeTruthy()
    expect(removed).toContain('auth_token')
  })
})
