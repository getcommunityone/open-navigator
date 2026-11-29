import { describe, expect, it } from 'vitest'
import { activeNavKey } from './navActive'

describe('activeNavKey', () => {
  it('lights the home section in view, and nothing between sections', () => {
    expect(activeNavKey('/', 'data-stories')).toBe('stories')
    expect(activeNavKey('/', 'search')).toBe('search')
    expect(activeNavKey('/', 'how-it-works')).toBe('how')
    expect(activeNavKey('/', 'impact')).toBe('home')
    expect(activeNavKey('/', '')).toBe('home')
  })
  it('lights Data Stories on the hub and every story', () => {
    expect(activeNavKey('/stories')).toBe('stories')
    expect(activeNavKey('/stories/')).toBe('stories')
    expect(activeNavKey('/stories/data-centers')).toBe('stories')
    expect(activeNavKey('/challenge/data-centers')).toBe('stories')
    expect(activeNavKey('/stories-old')).toBeNull()
  })
  it('lights nothing on Places pages (Places left the primary nav, #1378)', () => {
    expect(activeNavKey('/jurisdictions')).toBeNull()
    expect(activeNavKey('/jurisdiction/0177256/meetings')).toBeNull()
  })
  it('lights Search on /search only, and ignores the home section off home', () => {
    expect(activeNavKey('/search')).toBe('search')
    expect(activeNavKey('/search', 'how-it-works')).toBe('search')
    expect(activeNavKey('/chat', 'search')).toBeNull()
  })
})
