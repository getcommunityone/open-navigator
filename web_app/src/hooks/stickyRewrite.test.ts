import { describe, expect, it } from 'vitest'
import { entrySeenAt, stickyRewrite } from './useStickyPlace'

const saved = { state: 'AL', city: 'Tuscaloosa' }
const sp = (s: string) => new URLSearchParams(s)

describe('stickyRewrite (#2426)', () => {
  it('rewrites an entry from before the pick that names another place', () => {
    const next = stickyRewrite({ pathname: '/browse-topics', search: sp('state=GA&topic=x'), saved, seenAt: 1, pickedAt: 2 })
    expect(next?.get('state')).toBe('AL')
    expect(next?.get('city')).toBe('Tuscaloosa')
    expect(next?.get('topic')).toBe('x')
  })
  it('on home, drops an older state or National so the picked town is read', () => {
    expect(stickyRewrite({ pathname: '/', search: sp('state=AL&story=data-centers'), saved, seenAt: 1, pickedAt: 2 })?.toString()).toBe('story=data-centers')
    expect(stickyRewrite({ pathname: '/', search: sp('scope=national'), saved, seenAt: 1, pickedAt: 2 })?.toString()).toBe('')
  })
  it('leaves entries made after the pick, and entries already on the picked place', () => {
    expect(stickyRewrite({ pathname: '/browse-topics', search: sp('state=GA'), saved, seenAt: 3, pickedAt: 2 })).toBeNull()
    expect(stickyRewrite({ pathname: '/browse-topics', search: sp('state=AL&city=Tuscaloosa'), saved, seenAt: 1, pickedAt: 2 })).toBeNull()
    expect(stickyRewrite({ pathname: '/', search: sp('story=jobs'), saved, seenAt: 1, pickedAt: 2 })).toBeNull()
  })
  it('leaves the state Reels plays, reached with Back after another town was picked (#5589)', () => {
    expect(stickyRewrite({ pathname: '/reels', search: sp('state=GA'), saved, seenAt: 1, pickedAt: 2 })).toBeNull()
  })
  it('does nothing with no pick or no saved place', () => {
    expect(stickyRewrite({ pathname: '/', search: sp('state=GA'), saved, seenAt: 1, pickedAt: 0 })).toBeNull()
    expect(stickyRewrite({ pathname: '/', search: sp('state=GA'), saved: null, seenAt: 1, pickedAt: 2 })).toBeNull()
  })
})

describe('entrySeenAt (#4273)', () => {
  const seen = { default: 1 } // the visit's first page, shown before the pick at 2
  const at = (first: boolean, loadType: string) => entrySeenAt({ seen, key: 'default', now: 5, first, loadType })
  const rewritten = (seenAt: number) =>
    stickyRewrite({ pathname: '/search', search: sp('q=zoning&state=GA'), saved, seenAt, pickedAt: 2 }) !== null

  it('a link opened after the pick keeps its own place', () => {
    expect(rewritten(at(true, 'navigate'))).toBe(false)
  })
  it('Back to the first page of the visit still takes the picked town', () => {
    expect(rewritten(at(false, 'navigate'))).toBe(true)
    expect(rewritten(at(true, 'back_forward'))).toBe(true)
  })
  it('an entry never shown is new', () => {
    expect(entrySeenAt({ seen, key: 'abc', now: 5, first: false, loadType: 'navigate' })).toBe(5)
  })
})
