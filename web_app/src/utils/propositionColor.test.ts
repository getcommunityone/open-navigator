import { describe, expect, it } from 'vitest'
import { PROPOSITION_DIRECTION, propositionDirection, restrictsTopic } from './propositionColor'

describe('propositionDirection: colour by what the action means for the problem (#2134)', () => {
  it('homelessness: services and capacity and shelter sites support; camping rules and clearing restrict', () => {
    expect(propositionDirection('homelessness-and-shelters.p1-continue-existing')).toBe('support')
    expect(propositionDirection('homelessness-and-shelters.p2-add-new-capacity')).toBe('support')
    expect(propositionDirection('homelessness-and-shelters.p3-camping-rules')).toBe('restrict')
    expect(propositionDirection('homelessness-and-shelters.p4-clear-encampment')).toBe('restrict')
    expect(propositionDirection('homelessness-and-shelters.p5-site')).toBe('support')
    expect(propositionDirection('homeless-encampments.p1-camping-rules')).toBe('restrict')
    expect(propositionDirection('homeless-encampments.p2-clear-encampment')).toBe('restrict')
    expect(propositionDirection('homeless-encampments.p3-site')).toBe('support')
  })
  it('data centers: allowing is support, requiring mitigation restricts', () => {
    expect(propositionDirection('data-centers.p1-approve-project')).toBe('support')
    expect(propositionDirection('data-centers.p2-siting')).toBe('support')
    expect(propositionDirection('data-centers.p3-mitigation')).toBe('restrict')
  })
  it('every entry has a direction and a reason, and unknown or missing slugs keep today\'s meaning', () => {
    for (const [slug, e] of Object.entries(PROPOSITION_DIRECTION)) {
      expect(['support', 'restrict'], slug).toContain(e.direction)
      expect(e.reason.length, slug).toBeGreaterThan(5)
    }
    expect(propositionDirection('no-such.p1-x')).toBe('support')
    expect(propositionDirection(null)).toBe('support')
    expect(restrictsTopic('homelessness-and-shelters.p4-clear-encampment')).toBe(true)
    expect(restrictsTopic(undefined)).toBe(false)
  })
})
