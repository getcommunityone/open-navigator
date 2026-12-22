import { describe, expect, it } from 'vitest'
import { captionText, withoutHeadlineCount, type Caption } from './storyCaption'

const base = { place: 'Alabama', basis: 'b', ai: false } as const
const T = { blank: 'topic' } as const
const P = { blank: 'place' } as const

describe('withoutHeadlineCount: the KPI strip gives the count, the headline does not repeat it', () => {
  it('drops " in N meetings" from a plain-volume headline', () => {
    const c = { ...base, kind: 'volume', template: [P, ' talked about ', T, ' in 2,493 meetings.'] } as unknown as Caption
    expect(captionText(withoutHeadlineCount(c), 'data centers')).toBe('Alabama talked about data centers.')
  })
  it('keeps one meeting and other kinds unchanged', () => {
    const one = { ...base, kind: 'volume', template: [P, ' talked about ', T, ' in 1 meeting.'] } as unknown as Caption
    expect(captionText(withoutHeadlineCount(one), 'data centers')).toBe('Alabama talked about data centers.')
    const other = { ...base, kind: 'disagreement', template: [P, ' is divided on ', T, '.'] } as unknown as Caption
    expect(withoutHeadlineCount(other)).toBe(other)
  })
  it('drops the number from a data-center term-match headline (#3012)', () => {
    const c = { ...base, kind: 'volume', template: [P, ' has 109 meetings whose records mention ', T, '.'] } as unknown as Caption
    expect(captionText(withoutHeadlineCount(c), 'data centers')).toBe('Alabama has meetings whose records mention data centers.')
  })
})
