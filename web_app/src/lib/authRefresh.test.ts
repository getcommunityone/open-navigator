import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { failedReadSignsOut } from './authRefresh'

describe('a failed read of the account (#5514)', () => {
  it('signs out on the first read of a visit, whatever went wrong, as before', () => {
    for (const status of [401, 403, 500, 502, null]) expect(failedReadSignsOut(status, false)).toBe(true)
  })

  it('a refresh after a change signs out only when the token is no longer good', () => {
    expect(failedReadSignsOut(401, true)).toBe(true)
    expect(failedReadSignsOut(403, true)).toBe(true)
  })

  it('a refresh leaves the person signed in through a server problem or a dropped connection', () => {
    for (const status of [500, 502, 503, 429, null]) expect(failedReadSignsOut(status, true)).toBe(false)
  })

  it('is the rule the account context uses, and refreshUser is the refresh', () => {
    const context = readFileSync(new URL('../contexts/AuthContext.tsx', import.meta.url), 'utf8')
    expect(context).toContain('if (failedReadSignsOut(response.status, refresh)) signOut();')
    expect(context).toContain('if (failedReadSignsOut(null, refresh)) signOut();')
    expect(context).toContain('await fetchUser(authToken, true);')
    expect(context.match(/localStorage\.removeItem\('auth_token'\)/g)).toHaveLength(2)
  })
})
