// A follow pressed before signing in, from the press to the return (#5593): the real sign-in code (`AuthContext`), storage and
// `useKeptFollow`, with the API and the browser stood in for. There is no DOM here, so `useState` and `useEffect` are a small
// stand-in that keeps state between renders and runs effects after them. The town and the reader are made up.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const page = vi.hoisted(() => ({
  state: [] as unknown[],
  deps: [] as (unknown[] | undefined)[],
  effects: [] as (() => unknown)[],
  at: 0,
  effectAt: 0,
  changed: false,
}))
vi.mock('react', async (load) => ({
  ...(await load<typeof import('react')>()),
  useState: (first: unknown) => {
    const i = page.at++
    if (!(i in page.state)) page.state[i] = typeof first === 'function' ? (first as () => unknown)() : first
    const set = (next: unknown) => {
      if (Object.is(page.state[i], next)) return
      page.state[i] = next
      page.changed = true
    }
    return [page.state[i], set]
  },
  useEffect: (run: () => unknown, deps?: unknown[]) => {
    const i = page.effectAt++
    const before = page.deps[i]
    if (before && deps && deps.every((d, n) => Object.is(d, before[n]))) return
    page.deps[i] = deps
    page.effects.push(run)
  },
}))

const server = vi.hoisted(() => ({ follows: new Map<string, boolean>(), account: 200, posts: [] as unknown[], down: false }))
vi.mock('../lib/api', () => ({
  tracedFetch: async () => ({ ok: server.account === 200, status: server.account, json: async () => ({ id: 1, email: 'reader@example.test' }) }),
  default: {
    get: async () => ({ data: { all_off: false } }),
    post: async (_: string, b: { target_type: string; target_id: string }) => {
      if (server.down) throw new Error('down')
      server.posts.push(b)
      const created = !server.follows.has(b.target_id)
      if (created) server.follows.set(b.target_id, true)
      const on = server.follows.get(b.target_id) === true
      return { data: { ...b, following: true, follower_count: 1, created, weekly_email: b.target_type === 'place' && on, topic_alerts: b.target_type === 'topic' && on } }
    },
  },
}))
vi.mock('../lib/analytics', () => ({ track: () => {}, trackAuthReturn: () => {}, startHeldAnalytics: () => {} }))

import { useKeptFollow } from '../hooks/useKeptFollow'
import { followKeys } from '../lib/follows'
import { clearNotice, currentNotice, showNotice } from '../lib/notice'
import { PENDING_FOR_MS, PENDING_KEY } from '../lib/pendingFollow'
import { AuthProvider, useAuth } from './AuthContext'

const SITE = 'https://navigator.example'
const town = { type: 'place' as const, id: 'testville_1', name: 'Testville' }
const session = new Map<string, string>()
const local = new Map<string, string>()
const store = (m: Map<string, string>) => ({ getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) })
let heard: Record<string, (e: unknown) => void>
let auth: ReturnType<typeof useAuth>
let qc: QueryClient

function App() {
  useKeptFollow()
  auth = useAuth()
  return null
}

/** Draws, runs effects and waits for answers until nothing changes. */
async function settle() {
  do {
    page.changed = false
    Object.assign(page, { at: 0, effectAt: 0 })
    renderToStaticMarkup(<QueryClientProvider client={qc}><AuthProvider><App /></AuthProvider></QueryClientProvider>)
    for (const run of page.effects.splice(0)) run()
    await new Promise((done) => setTimeout(done, 5))
  } while (page.changed)
}

/** A page load: storage stays, everything else starts again. */
async function load(search = '') {
  Object.assign(page, { state: [], deps: [], effects: [] })
  clearNotice()
  heard = {}
  qc = new QueryClient()
  vi.stubGlobal('window', {
    location: { search, pathname: '/town', hash: '', origin: SITE, href: `${SITE}/town${search}` },
    history: { replaceState: () => {} },
    addEventListener: (name: string, tell: (e: unknown) => void) => (heard[name] = tell),
    removeEventListener: () => {},
    sessionStorage: store(session),
  })
  await settle()
}

/** Signed out, on the town's page: Follow, then a provider in the prompt. */
async function leaveToSignIn() {
  await load()
  auth.login('google', `${SITE}/town`, town)
  expect(session.has(PENDING_KEY)).toBe(true)
}

beforeEach(() => {
  session.clear()
  local.clear()
  Object.assign(server, { account: 200, down: false, posts: [] })
  server.follows.clear()
  vi.stubGlobal('localStorage', store(local))
  vi.stubGlobal('sessionStorage', store(session))
  vi.stubGlobal('document', { title: '', activeElement: null })
  vi.spyOn(console, 'error').mockImplementation(() => {})
})
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const nothingFollowed = () => {
  expect(server.posts).toEqual([])
  expect(session.has(PENDING_KEY)).toBe(false)
  expect(currentNotice()).toBeNull()
}

describe('back from signing in', () => {
  it('follows the town once, says so, and the button reads Following', async () => {
    await leaveToSignIn()
    await load('?token=t1&auth=login')
    expect(auth.isAuthenticated).toBe(true)
    expect(server.posts).toEqual([{ target_type: 'place', target_id: 'testville_1' }])
    expect(currentNotice()!.text).toBe('Following Testville. Its weekly email is on.')
    expect(currentNotice()!.undo).toBeDefined()
    expect(qc.getQueryData(followKeys.mine('place', 'testville_1'))).toBe(true)
    expect(session.has(PENDING_KEY)).toBe(false)
  })

  it('sends it once when the page is reloaded right after', async () => {
    await leaveToSignIn()
    await load('?token=t1&auth=login')
    await load()
    expect(auth.isAuthenticated).toBe(true)
    expect(server.posts).toHaveLength(1)
    expect(currentNotice()).toBeNull()
  })

  it('changes nothing for a reader who already followed it, and says so', async () => {
    server.follows.set('testville_1', false)
    await leaveToSignIn()
    await load('?token=t1&auth=login')
    expect(server.follows.get('testville_1')).toBe(false)
    expect(currentNotice()!.text).toBe('You already follow Testville. Its weekly email is off.')
    expect(currentNotice()!.undo).toBeUndefined()
  })

  it('says so when the follow can’t be sent', async () => {
    await leaveToSignIn()
    server.down = true
    await load('?token=t1&auth=login')
    expect(currentNotice()!.text).toBe('You’re signed in, but we couldn’t follow Testville. Please press Follow again.')
  })
})

describe('nothing is followed', () => {
  it('after a plain Sign in from the header, even with one left over', async () => {
    await leaveToSignIn()
    auth.login('google', `${SITE}/town`)
    expect(session.has(PENDING_KEY)).toBe(false)
    await load('?token=t1&auth=login')
    expect(auth.isAuthenticated).toBe(true)
    nothingFollowed()
  })

  it('after a sign-in that failed', async () => {
    await leaveToSignIn()
    await load('?error=access_denied')
    expect(session.has(PENDING_KEY)).toBe(false)
    await load('?token=t1&auth=login')
    nothingFollowed()
  })

  it('after a cancelled sign-in, whether the page loads again or is shown as it was', async () => {
    await leaveToSignIn()
    await load()
    expect(session.has(PENDING_KEY)).toBe(false)
    auth.login('google', `${SITE}/town`, town)
    heard.pageshow!({ persisted: false })
    expect(session.has(PENDING_KEY)).toBe(true)
    heard.pageshow!({ persisted: true })
    expect(session.has(PENDING_KEY)).toBe(false)
    await load('?token=t1&auth=login')
    nothingFollowed()
  })

  it('after signing out, which also takes the message and its Undo away', async () => {
    await load('?token=t1&auth=login')
    auth.login('google', `${SITE}/town`, town)
    showNotice({ text: 'Following Testville.', undo: () => {} })
    auth.logout()
    expect(session.has(PENDING_KEY)).toBe(false)
    await load('?token=t2&auth=login')
    nothingFollowed()
  })

  it('15 minutes later', async () => {
    await leaveToSignIn()
    vi.spyOn(Date, 'now').mockReturnValue(Date.now() + PENDING_FOR_MS)
    await load('?token=t1&auth=login')
    expect(auth.isAuthenticated).toBe(true)
    nothingFollowed()
  })

  it('when the account is refused', async () => {
    await leaveToSignIn()
    server.account = 401
    await load('?token=t1&auth=login')
    expect(auth.isAuthenticated).toBe(false)
    nothingFollowed()
  })
})
