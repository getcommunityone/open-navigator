import { describe, expect, it } from 'vitest'
import { buildTopicFinding, clearLabelY, extractComparableTrend } from './storiesChart'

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

describe('clearLabelY: a label sits above the line it is over (#5552)', () => {
  // On screen, y grows downwards: 40 is higher than 90.
  it('clears a point the label is over, not only its own', () => {
    const line = [{ x: 0, y: 90 }, { x: 80, y: 40 }, { x: 100, y: 70 }]
    expect(clearLabelY(line, 60, 100, 10)).toBe(30)
  })

  it('clears the line where it runs under the label’s edge, between two points', () => {
    const line = [{ x: 0, y: 40 }, { x: 100, y: 80 }]
    expect(clearLabelY(line, 50, 100, 10)).toBe(50)
  })

  it('sits just over its own point when nothing else is there, and says so when there is no line', () => {
    expect(clearLabelY([{ x: 0, y: 90 }, { x: 100, y: 70 }], 60, 100, 10)).toBe(60)
    expect(clearLabelY([], 60, 100, 10)).toBeNull()
  })
})
