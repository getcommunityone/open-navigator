import { describe, expect, it } from 'vitest'
import { LENS_ORDER_RULE, lensRuleLine } from './lensRule'

describe('lens order rule (#1879)', () => {
  it('states a rule for each home lens, in plain words', () => {
    expect(LENS_ORDER_RULE.contested).toBe('Most opposing views first.')
    expect(LENS_ORDER_RULE.flags).toBe('Most unusual first.')
    for (const s of Object.values(LENS_ORDER_RULE)) expect(s).not.toMatch(/score|interestingness|anomaly|conflict/i)
  })

  it('follows the window note when the cards widened', () => {
    expect(lensRuleLine('contested', null)).toBe('Most opposing views first.')
    expect(lensRuleLine('flags', 'Nothing in the past month — showing the past year.')).toBe(
      'Nothing in the past month — showing the past year. Most unusual first.',
    )
  })
})
