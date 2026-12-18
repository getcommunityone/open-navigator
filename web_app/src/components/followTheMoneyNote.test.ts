import { describe, expect, it } from 'vitest'
import { NATIONAL_SOURCE_NOTE } from './FollowTheMoney'

describe("Money Moves source note in plain words (#4629)", () => {
  it('names each source without builder words', () => {
    expect(NATIONAL_SOURCE_NOTE).toMatch(/public meeting records/)
    expect(NATIONAL_SOURCE_NOTE).toMatch(/Form 990/)
    for (const word of [/warehouse/i, /money-flagged/i, /Schedule I/, /\bedges?\b/i, /decomposition/i]) {
      expect(NATIONAL_SOURCE_NOTE).not.toMatch(word)
    }
  })
})
