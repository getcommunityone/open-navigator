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
  it('data centers: approving the developer\'s project or site is red; mitigation conditions are green (owner: green is anti developer)', () => {
    expect(propositionDirection('data-centers.p1-approve-project')).toBe('restrict')
    expect(propositionDirection('data-centers.p2-siting')).toBe('restrict')
    expect(propositionDirection('data-centers.p3-mitigation')).toBe('support')
  })
  it('Flock: more surveillance is red, limits and removal are green', () => {
    expect(propositionDirection('license-plate-readers.p1-procure')).toBe('restrict')
    expect(propositionDirection('license-plate-readers.p2-limits')).toBe('support')
    expect(propositionDirection('license-plate-readers.p3-remove')).toBe('support')
  })
  it('short-term rentals: permitting operators is red, rules and caps protecting neighbours are green', () => {
    expect(propositionDirection('short-term-rentals.p1-permit')).toBe('restrict')
    expect(propositionDirection('short-term-rentals.p2-operating-rules')).toBe('support')
    expect(propositionDirection('short-term-rentals.p3-moratorium-cap')).toBe('support')
  })
  it('traffic safety: every measure that protects people on the street is green, a lower speed limit included', () => {
    for (const p of ['p1-install-measure', 'p2-lower-speed-limit', 'p3-safety-plan', 'p4-location-design']) {
      expect(propositionDirection(`traffic-safety.${p}`)).toBe('support')
    }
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
