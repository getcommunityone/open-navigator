// #1181: Search offers "Include all of <County>" only when the city's county is known from data and named.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'

import { CountyBroadenView, broadenTarget, countyLabel, type CountyOf } from './CountyBroaden'

const row = (over: Partial<CountyOf>): CountyOf => ({
  state_code: 'AL', city: 'Tuscaloosa', county_fips: '01125', county_name: 'Tuscaloosa', matched: 'one', ...over,
})

describe('broadenTarget', () => {
  it('names the county for a city with one county', () => {
    expect(broadenTarget(row({}))).toEqual({ fips: '01125', label: 'Tuscaloosa County' })
  })
  it('keeps a name that already says what it is', () => {
    expect(countyLabel('Jefferson Parish')).toBe('Jefferson Parish')
  })
  it.each([
    ['no county', row({ matched: 'none', county_fips: null, county_name: null })],
    ['more than one county', row({ matched: 'ambiguous', county_fips: null, county_name: null })],
    ['crosswalk not published', row({ matched: 'unavailable', county_fips: null, county_name: null })],
    ['a county with no name', row({ county_name: null })],
  ])('offers nothing for %s', (_n, data) => {
    expect(broadenTarget(data)).toBeNull()
  })
  it('offers nothing before the lookup answers', () => {
    expect(broadenTarget(undefined)).toBeNull()
  })
})

describe('CountyBroadenView', () => {
  const html = (on: boolean, data: CountyOf | undefined) =>
    renderToStaticMarkup(<CountyBroadenView target={broadenTarget(data)} on={on} onChange={() => {}} />)

  it('shows the toggle for a city with a county, unchecked then checked', () => {
    expect(html(false, row({}))).toContain('Include all of Tuscaloosa County')
    expect(html(false, row({}))).not.toContain('checked')
    expect(html(true, row({}))).toContain('checked')
  })
  it('shows nothing for a city without a county', () => {
    expect(html(false, row({ matched: 'none', county_fips: null, county_name: null }))).toBe('')
  })
})
