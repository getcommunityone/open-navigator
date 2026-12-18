// #4145: the Places filters are read from and written to the URL, and nothing else.
import { describe, expect, it } from 'vitest'
import { NO_PLACES_FILTERS, hasPlacesFilter, pageWindow, readPlacesFilters, writePlacesFilters } from './placesFilters'

const read = (s: string) => readPlacesFilters(new URLSearchParams(s))

describe('Places filters in the URL', () => {
  it('survive a round trip', () => {
    const url = 'q=park&state=AL&city=Tuscaloosa&levels=city%2Cspecial_district&function=24&min_population=50000&has_website=true&page=3'
    expect(writePlacesFilters(read(url)).toString()).toBe(url)
  })

  it('a changed state replaces the one before', () => {
    expect(writePlacesFilters({ ...read('state=AL&min_population=10000'), state: 'TX' }).toString()).toBe('state=TX&min_population=10000')
  })

  it('a filter that is off leaves the URL', () => {
    expect(writePlacesFilters(NO_PLACES_FILTERS).toString()).toBe('')
  })

  it('ignore a size that is not a choice, and a page that is not one', () => {
    expect(read('min_population=7').minPopulation).toBe(0)
    expect(read('min_population=abc&page=-2')).toEqual(NO_PLACES_FILTERS)
  })

  it('drop the district filters with the Special Districts level', () => {
    expect(writePlacesFilters({ ...read('levels=special_district&function=24&district_county=c1'), levels: ['city'] }).toString()).toBe('levels=city')
  })

  it('ignores ?county=, which the search API does not apply (#4151)', () => {
    expect(read('county=Tuscaloosa&state=AL')).toEqual({ ...NO_PLACES_FILTERS, state: 'AL' })
    expect(writePlacesFilters(read('county=Tuscaloosa&state=AL')).toString()).toBe('state=AL')
    expect(hasPlacesFilter(read('county=Tuscaloosa'))).toBe(false)
  })

  it('size and website each count as a filter on their own', () => {
    expect(hasPlacesFilter(read('min_population=10000'))).toBe(true)
    expect(hasPlacesFilter(read('has_website=true'))).toBe(true)
    expect(hasPlacesFilter(read('q=park'))).toBe(false)
  })
})

describe('pageWindow', () => {
  it('follows the current page', () => {
    expect(pageWindow(1, 51)).toEqual([1, 2, 3, 4, 5])
    expect(pageWindow(20, 51)).toEqual([18, 19, 20, 21, 22])
    expect(pageWindow(51, 51)).toEqual([47, 48, 49, 50, 51])
    expect(pageWindow(1, 2)).toEqual([1, 2])
  })
})
