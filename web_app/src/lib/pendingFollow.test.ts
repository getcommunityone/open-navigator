// What is remembered of a follow pressed before signing in, and for how long (#5593). The town is a test stand-in.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { forgetFollow, PENDING_FOR_MS, PENDING_KEY, rememberFollow, takeFollow } from './pendingFollow'

const session = new Map<string, string>()
const store = { getItem: (k: string) => session.get(k) ?? null, setItem: (k: string, v: string) => void session.set(k, v), removeItem: (k: string) => void session.delete(k) }
const town = { type: 'place' as const, id: 'testville_1', name: 'Testville' }
const T = Date.parse('2026-12-29T15:00:00Z')

beforeEach(() => {
  session.clear()
  vi.stubGlobal('window', { sessionStorage: store })
})
afterEach(() => vi.unstubAllGlobals())

describe('a follow pressed before signing in', () => {
  it('is kept as the kind, the id, the name and the time, and nothing else', () => {
    rememberFollow({ ...town, email: 'someone@example.test', token: 'x' } as never, T)
    expect(JSON.parse(session.get(PENDING_KEY)!)).toEqual({ type: 'place', id: 'testville_1', name: 'Testville', at: T })
  })

  it('leaves storage as it is read, so it is read once', () => {
    rememberFollow(town, T)
    expect(takeFollow(T + 1000)).toEqual(town)
    expect(session.size).toBe(0)
    expect(takeFollow(T + 1000)).toBeNull()
  })

  it('is dropped at 15 minutes, and by a clock set back', () => {
    for (const [after, kept] of [[PENDING_FOR_MS - 1, true], [PENDING_FOR_MS, false], [-1, false]] as const) {
      rememberFollow(town, T)
      expect(takeFollow(T + after) !== null).toBe(kept)
      expect(session.size).toBe(0)
    }
  })

  it('is forgotten when asked', () => {
    rememberFollow(town, T)
    forgetFollow()
    expect(session.size).toBe(0)
  })

  it('is nothing when storage holds something else, or refuses', () => {
    for (const bad of ['not json', 'null', '{}', JSON.stringify({ type: 'neighborhood', id: 'x', name: 'x', at: T }), JSON.stringify({ type: 'place', id: '', name: 'x', at: T })]) {
      session.set(PENDING_KEY, bad)
      expect(takeFollow(T)).toBeNull()
      expect(session.size).toBe(0)
    }
    const refuse = () => {
      throw new Error('refused')
    }
    vi.stubGlobal('window', { sessionStorage: { getItem: refuse, setItem: refuse, removeItem: refuse } })
    expect(() => rememberFollow(town)).not.toThrow()
    expect(takeFollow()).toBeNull()
  })
})
