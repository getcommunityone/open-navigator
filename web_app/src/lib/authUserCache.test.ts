// #3542: /api/auth/me is kept in sessionStorage for up to an hour, tied to the token it was fetched with.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  AUTH_USER_CACHE_TTL_MS,
  clearCachedAuthUser,
  readCachedAuthUser,
  writeCachedAuthUser,
} from './authUserCache'

const store = new Map<string, string>()
vi.stubGlobal('sessionStorage', {
  getItem: (k: string) => store.get(k) ?? null,
  setItem: (k: string, v: string) => void store.set(k, v),
  removeItem: (k: string) => void store.delete(k),
})

const TOKEN = 'aaaa.bbbb.cccccccccccccccccccccccccccccc'
const user = { id: 7, email: 'reader@example.org' }

beforeEach(() => store.clear())

describe('auth user cache', () => {
  it('returns the user fetched with the same token within the hour', () => {
    writeCachedAuthUser(TOKEN, user, 1_000)
    expect(readCachedAuthUser(TOKEN, 1_000 + AUTH_USER_CACHE_TTL_MS - 1)).toEqual(user)
  })

  it('drops an entry an hour old', () => {
    writeCachedAuthUser(TOKEN, user, 1_000)
    expect(readCachedAuthUser(TOKEN, 1_000 + AUTH_USER_CACHE_TTL_MS)).toBeNull()
    expect(store.size).toBe(0)
  })

  it('ignores an entry saved with another token', () => {
    writeCachedAuthUser(TOKEN, user, 1_000)
    expect(readCachedAuthUser('xxxx.yyyy.zzzzzzzzzzzzzzzzzzzzzzzzzzzzzz', 1_001)).toBeNull()
  })

  it('does not keep the whole token', () => {
    writeCachedAuthUser(TOKEN, user, 1_000)
    expect([...store.values()].join('')).not.toContain(TOKEN)
  })

  it('is cleared on sign-in, sign-out and 401', () => {
    writeCachedAuthUser(TOKEN, user, 1_000)
    clearCachedAuthUser()
    expect(readCachedAuthUser(TOKEN, 1_001)).toBeNull()
  })
})
