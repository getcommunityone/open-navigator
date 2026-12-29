import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { failedReadSignsOut } from './authRefresh'

describe('a failed read of the account (#5514, #5518)', () => {
  it('signs out when the server says the token is no longer good', () => {
    for (const status of [401, 403]) expect(failedReadSignsOut(status)).toBe(true)
  })

  it('keeps the token through a server problem or a dropped connection, on the first read of a visit too', () => {
    for (const status of [500, 502, 503, 429, null]) expect(failedReadSignsOut(status)).toBe(false)
  })

  it('is the one rule for every read of the account: the first of a visit and a refresh after a change', () => {
    const context = readFileSync(new URL('../contexts/AuthContext.tsx', import.meta.url), 'utf8')
    expect(context).toContain('if (failedReadSignsOut(response.status)) signOut();')
    expect(context).toContain('if (failedReadSignsOut(null)) signOut();')
    // Only that rule and the person's own sign-out remove the token.
    expect(context.match(/localStorage\.removeItem\('auth_token'\)/g)).toHaveLength(2)
  })
})
