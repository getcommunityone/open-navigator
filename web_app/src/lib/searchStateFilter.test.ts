// #4144: choosing a state on Search writes that state, not the one before, and keeps the filters that still apply.
import { describe, expect, it } from 'vitest'
import { withStateFilter } from './searchStateFilter'

const after = (url: string, code: string, query = '') => withStateFilter(new URLSearchParams(url), code, query).toString()

describe('withStateFilter', () => {
  it('replaces the state before', () => {
    expect(after('q=water&state=AL', 'TX', 'water')).toBe('q=water&state=TX')
  })

  it('clears the state for All States', () => {
    expect(after('q=water&state=AL', '', 'water')).toBe('q=water')
  })

  it("drops the old state's city, county and body, and goes back to page 1", () => {
    expect(after('state=AL&city=Tuscaloosa&county=01125&body=council&page=4&tab=meetings', 'TX')).toBe('state=TX')
  })

  it('keeps the other filters', () => {
    expect(after('types=meetings&sort=date&topic_id=100001', 'TX')).toBe('types=meetings&sort=date&topic_id=100001&state=TX')
  })
})
