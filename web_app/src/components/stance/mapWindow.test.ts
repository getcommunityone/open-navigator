import { describe, expect, it } from 'vitest'
import { DEFAULT_MAP_WINDOW, MAP_WINDOWS, emptyWindows, isMapWindow, mapWindowWords, parseMapWindow, periodWords, withMapWindow } from './mapWindow'
import { windowsToTry } from '../../utils/homeWindow'

describe('the period a unit-readings map counts (#3036)', () => {
  it('is the past 3 months unless the link says otherwise', () => {
    expect(DEFAULT_MAP_WINDOW).toBe('quarter')
    expect(parseMapWindow(new URLSearchParams(''))).toBe('quarter')
    expect(parseMapWindow(new URLSearchParams('state=AL&window=year'))).toBe('year')
    expect(parseMapWindow(new URLSearchParams('window=all'))).toBe('all')
    // A window the map does not offer is no request at all.
    expect(parseMapWindow(new URLSearchParams('window=month'))).toBe('quarter')
    expect(parseMapWindow(new URLSearchParams('window=decade'))).toBe('quarter')
  })

  it('keeps the rest of the link, and leaves the default out of it', () => {
    const start = new URLSearchParams('state=AL&layer=comments')
    expect(withMapWindow(start, 'year').toString()).toBe('state=AL&layer=comments&window=year')
    expect(withMapWindow(new URLSearchParams('state=AL&window=all'), 'quarter').toString()).toBe('state=AL')
    // The link it was given is not changed.
    expect(start.toString()).toBe('state=AL&layer=comments')
  })

  it('has the words for the switch and for a sentence', () => {
    expect(MAP_WINDOWS.map(mapWindowWords)).toEqual(['Past 3 months', 'Past year', 'All time'])
    expect(periodWords('quarter')).toBe('the past 3 months')
    expect(periodWords('year')).toBe('the past year')
    // All time is left unsaid in a title; so is anything unknown.
    expect(periodWords('all')).toBeNull()
    expect(periodWords('month')).toBeNull()
    expect(periodWords(null)).toBeNull()
  })

  it('widens in the order of the switch, through periods the switch offers', () => {
    expect(windowsToTry('quarter')).toEqual(['quarter', 'year', 'all'])
    expect(windowsToTry('year')).toEqual(['year', 'all'])
    expect(windowsToTry('all')).toEqual(['all'])
    for (const w of windowsToTry('quarter')) expect(isMapWindow(w)).toBe(true)
  })

  it('knows which periods were tried and held nothing', () => {
    expect(emptyWindows('quarter', 'quarter')).toEqual([])
    expect(emptyWindows('quarter', 'year')).toEqual(['quarter'])
    expect(emptyWindows('quarter', 'all')).toEqual(['quarter', 'year'])
    expect(emptyWindows('year', 'all')).toEqual(['year'])
    expect(emptyWindows(undefined, 'all')).toEqual([])
  })
})
