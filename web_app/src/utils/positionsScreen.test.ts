import { describe, expect, it } from 'vitest'
import { positionsContext, positionsHeadline, type PositionsScreenInput } from './positionsScreen'

// #2161: under Compare: Officials (side=council) the "Who spoke" screen names voting officials, never "the public".
const base = (who: PositionsScreenInput['who'], over: Partial<PositionsScreenInput> = {}): PositionsScreenInput => ({
  who,
  verdict: { kind: 'majority', side: 'against', count: 12, of: 20 },
  spoke: 20,
  topicWord: 'data centers',
  where: 'in Alabama',
  placeWord: 'Alabama',
  scopeIntro: 'In Alabama',
  againstVerb: 'mostly opposed it',
  forVerb: 'mostly supported it',
  ...over,
})

describe('positions screen names whose counts it prints (#2161)', () => {
  it('council: majority, split, too few, none and no reading name voting officials', () => {
    expect(positionsHeadline(base('council'))).toBe('In Alabama, voting officials mostly opposed data centers.')
    expect(positionsHeadline(base('council', { verdict: { kind: 'split', of: 20 } }))).toBe('Officials in Alabama are divided on data centers.')
    expect(positionsHeadline(base('council', { verdict: { kind: 'too_few', of: 2 } }))).toBe(
      'Too few meetings where voting officials took a side to say which way Alabama leans.',
    )
    expect(positionsHeadline(base('council', { spoke: 0 }))).toBe('No voting official took a side on data centers in the meetings read in Alabama.')
    expect(positionsHeadline(base('council', { verdict: null }))).toBe('No position of voting officials is on record for these meetings yet.')
    for (const v of [base('council'), base('council', { verdict: { kind: 'split', of: 20 } })]) {
      expect(positionsHeadline(v)).not.toMatch(/public/i)
      expect(positionsContext(v)).not.toMatch(/public/i)
    }
    expect(positionsContext(base('council'))).toBe(
      "12 of 20 meetings where voting officials took a side. An AI read each meeting's transcript for voting officials' position: these are meetings, never counted speakers.",
    )
  })

  it('public and all keep their wording', () => {
    expect(positionsHeadline(base('public'))).toBe('In Alabama, the public mostly opposed data centers.')
    expect(positionsHeadline(base('public', { verdict: { kind: 'split', of: 20 } }))).toBe('The public in Alabama is divided on data centers.')
    expect(positionsContext(base('public'))).toContain('12 of 20 meetings where the public spoke.')
    expect(positionsHeadline(base('all', { verdict: { kind: 'split', of: 20 } }))).toBe('The public and officials in Alabama are divided on data centers.')
    expect(positionsContext(base('all', { verdict: { kind: 'split', of: 20 } }))).toContain('The public or officials took a side in 20 meetings.')
  })
})
