import { describe, expect, it } from 'vitest'
import { buildTopicFinding, extractComparableTrend } from './storiesChart'

describe('buildTopicFinding (#5402)', () => {
  it('never calls a missing count "no meetings"', () => {
    const copy = buildTopicFinding({
      slug: 'data-centers', title: 'Data centers', scope: { stateCode: undefined, city: null } as never,
      trend: extractComparableTrend(undefined), totalMeetings: null,
    }) // prettier-ignore
    expect(copy.headline).not.toMatch(/no recorded/i)
    expect(copy.headline).toContain('Data centers ·')
  })
})
