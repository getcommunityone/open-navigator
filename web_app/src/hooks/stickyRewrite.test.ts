import { describe, expect, it } from 'vitest'
import { stickyRewrite } from './useStickyPlace'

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
  it('does nothing with no pick or no saved place', () => {
    expect(stickyRewrite({ pathname: '/', search: sp('state=GA'), saved, seenAt: 1, pickedAt: 0 })).toBeNull()
    expect(stickyRewrite({ pathname: '/', search: sp('state=GA'), saved: null, seenAt: 1, pickedAt: 2 })).toBeNull()
  })
})
