// The signed-in user from /api/auth/me, kept in sessionStorage for up to an hour (#3542), so a full page load
// doesn't ask the API (and wake the database) for a user it already knows. The entry is tied to the token it was
// fetched with: a different token, an expired entry, sign-in, sign-out or a 401 drops it. It holds only the reader's
// own profile, in their own tab; nothing here is shared or sent anywhere.

const KEY = 'auth_me_cache'
export const AUTH_USER_CACHE_TTL_MS = 60 * 60 * 1000

type Entry<T> = { tokenTail: string; savedAt: number; user: T }

/** A short tail of the token, enough to tell two tokens apart without keeping a second copy of the whole token. */
function tokenTail(token: string): string {
  return token.slice(-24)
}

function storage(): Storage | null {
  try {
    return typeof sessionStorage !== 'undefined' ? sessionStorage : null
  } catch {
    return null // storage blocked (private mode, sandboxed frame)
  }
}

/** The cached user for `token`, or null when there is none, it belongs to another token, or it is over an hour old. */
export function readCachedAuthUser<T>(token: string, now: number = Date.now()): T | null {
  const store = storage()
  if (!store) return null
  try {
    const raw = store.getItem(KEY)
    if (!raw) return null
    const entry = JSON.parse(raw) as Entry<T>
    const age = now - entry.savedAt
    if (entry.tokenTail !== tokenTail(token) || !(age >= 0 && age < AUTH_USER_CACHE_TTL_MS) || !entry.user) {
      store.removeItem(KEY)
      return null
    }
    return entry.user
  } catch {
    return null
  }
}

export function writeCachedAuthUser<T>(token: string, user: T, now: number = Date.now()): void {
  const entry: Entry<T> = { tokenTail: tokenTail(token), savedAt: now, user }
  try {
    storage()?.setItem(KEY, JSON.stringify(entry))
  } catch {
    // quota or blocked storage: the next load just asks the API again
  }
}

export function clearCachedAuthUser(): void {
  try {
    storage()?.removeItem(KEY)
  } catch {
    // nothing to clear
  }
}
