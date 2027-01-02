// What /auth/me sends, and what the pages read (#6090).
import { describe, expect, it } from 'vitest'
import { accountUser, type AccountAnswer } from './accountUser'
import source from './AuthContext.tsx?raw'

// Typed as the API's own answer: a renamed field fails the type check here before it reaches a reader.
const ANSWER: AccountAnswer = {
  user_id: 42, email: 'reader@example.org', username: null, full_name: null, avatar_url: null, oauth_provider: null,
  state: 'Alabama', county: null, city: 'Sampleton', school_board: null, profile_completed: true, is_admin: false,
}

describe('the signed-in reader (#6090)', () => {
  it('has the id the pages ask for', () => {
    const user = accountUser<{ id: number; email: string; city?: string }>(ANSWER)
    expect(user.id).toBe(42)
    expect(user).toMatchObject({ email: 'reader@example.org', city: 'Sampleton' })
  })

  it('has it too when an older page kept the answer in the tab, in either shape', () => {
    expect(accountUser(JSON.parse(JSON.stringify(ANSWER))).id).toBe(42)
    expect(accountUser({ id: 7 }).id).toBe(7)
  })

  it('is read that way from the API and from the tab: nothing sets the answer as it came', () => {
    const set = [...source.matchAll(/setUser\(([^;]*)\);/g)].map((m) => m[1]).filter((v) => v !== 'null')
    expect(set).toEqual(['accountUser<User>(cached)', 'accountUser<User>(userData)'])
  })
})
