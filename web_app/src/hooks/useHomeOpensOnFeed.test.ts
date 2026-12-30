// Who gets the picture card and who gets the feed first (#5532). The town is a test stand-in.
import { describe, expect, it } from 'vitest'
import { homeOpensOnFeed } from './useHomeOpensOnFeed'

const town = { state: 'AL', city: 'Testville', county: '' }
const out = { signedIn: false, loading: false, token: false }

describe('homeOpensOnFeed', () => {
  it('is for a signed-in reader with a town', () => {
    expect(homeOpensOnFeed({ ...out, signedIn: true }, town)).toBe(true)
  })

  it('is not for a reader who is signed out, or who has no town: the picture card asks for one', () => {
    expect(homeOpensOnFeed(out, town)).toBe(false)
    expect(homeOpensOnFeed({ ...out, signedIn: true }, null)).toBe(false)
    expect(homeOpensOnFeed({ ...out, signedIn: true }, { state: 'AL', city: '', county: '' })).toBe(false)
  })

  it('waits for a signed-in reader’s follows, which may name their town (#5628): no picture card that then goes', () => {
    expect(homeOpensOnFeed({ ...out, signedIn: true }, null, true)).toBe(true)
    expect(homeOpensOnFeed({ ...out, signedIn: true }, null, false)).toBe(false)
    expect(homeOpensOnFeed(out, null, true)).toBe(false)
  })

  it('is decided from the start while a kept sign-in is read, so the picture card never shows for a moment first', () => {
    expect(homeOpensOnFeed({ signedIn: false, loading: true, token: true }, town)).toBe(true)
    // No sign-in in this browser: nothing to wait for.
    expect(homeOpensOnFeed({ signedIn: false, loading: true, token: false }, town)).toBe(false)
    // The kept sign-in had run out: once it has been read, the page is the signed-out one.
    expect(homeOpensOnFeed({ signedIn: false, loading: false, token: true }, town)).toBe(false)
  })
})
