import { describe, expect, it } from 'vitest'
import { closeDestination, previousEntry, recordLocation, showsPageClose } from './pageClose'

const cur = (search = '', pathname = '/browse-topics/all') => ({ pathname, search })

describe('closeDestination', () => {
  it('goes home keeping the city scope and topic when there is no history', () => {
    expect(closeDestination(cur('?state=AL&city=Tuscaloosa&topic=fluoride&x=1'), null)).toEqual({
      kind: 'to',
      to: '/?state=AL&city=Tuscaloosa&topic=fluoride',
      label: 'home',
    })
  })
  it('keeps the national scope', () => {
    expect(closeDestination(cur('?scope=national'), null)).toMatchObject({ to: '/?scope=national' })
  })
  it('goes home bare when there is no scope', () => {
    expect(closeDestination(cur(''), null)).toMatchObject({ to: '/' })
  })
  it('goes back when the previous entry is ours and the scope matches', () => {
    expect(closeDestination(cur('?state=AL'), { pathname: '/search', search: '?state=AL&q=x' })).toEqual({
      kind: 'back',
      label: 'search results',
    })
  })
  it('goes back when this page carries no scope', () => {
    expect(closeDestination(cur(''), { pathname: '/', search: '?state=AL' }).kind).toBe('back')
  })
  it('applies the current scope when the place changed on this page', () => {
    expect(closeDestination(cur('?state=GA&city=Atlanta'), { pathname: '/search', search: '?state=AL&city=Tuscaloosa&q=x' })).toMatchObject({
      kind: 'to',
      to: '/search?q=x&state=GA&city=Atlanta',
    })
  })
  it('does not go back to the same page', () => {
    expect(closeDestination(cur('?state=AL'), { pathname: '/browse-topics/all', search: '' })).toMatchObject({ to: '/?state=AL' })
  })
})

describe('trail', () => {
  it('knows the entry before an index and nothing before the first', () => {
    recordLocation({ pathname: '/a', search: '?s=1' }, 4)
    expect(previousEntry(5)).toEqual({ pathname: '/a', search: '?s=1' })
    expect(previousEntry(0)).toBeNull()
    expect(previousEntry(9)).toBeNull()
  })
})

describe('showsPageClose', () => {
  it('skips stories and home', () => {
    expect(showsPageClose('/stories/data-centers')).toBe(false)
    expect(showsPageClose('/stories/data-centers/alabama')).toBe(false)
    expect(showsPageClose('/')).toBe(false)
    expect(showsPageClose('/settings')).toBe(false)
  })
  it('skips the hubs reached from the site menu or the footer (#4568, #4594)', () => {
    for (const p of [
      '/stories',
      '/meetings',
      '/search',
      '/browse-topics',
      '/jurisdictions',
      '/nonprofits',
      '/your-town',
      '/alerts',
      '/policy-questions',
      '/decisions-map',
      '/how-it-works',
      '/chat',
      '/about',
      '/corrections',
      '/research',
      '/partners',
      '/profile',
      '/this-week',
      '/explore',
      '/developers',
      '/data-explorer',
    ]) {
      expect(showsPageClose(p)).toBe(false)
    }
  })
  it('skips the map the menu opens, and keeps the pages beside it (#5774)', () => {
    expect(showsPageClose('/data-explorer/map/us/2024/median_household_income')).toBe(false)
    expect(showsPageClose('/data-explorer/scorecard')).toBe(true)
  })
  it('skips a town’s front page, which has its breadcrumb, and keeps the sections under it (#5765)', () => {
    expect(showsPageClose('/jurisdiction/abc')).toBe(false)
    expect(showsPageClose('/jurisdiction/abc/')).toBe(false)
    expect(showsPageClose('/jurisdiction/abc/news')).toBe(true)
  })
  it('shows on sub-pages', () => {
    for (const p of [
      '/decisions/12',
      '/meetings/5',
      '/bill/7',
      '/jurisdiction/abc/meetings',
      '/browse-topics/all',
      '/where-towns-stand',
      '/decision-stance',
    ]) {
      expect(showsPageClose(p)).toBe(true)
    }
  })
})
