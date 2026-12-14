import { describe, expect, it } from 'vitest'
import { isFacebookVideoLink } from './facebookMeetings'

// #3510: a video on a government's own Facebook page is an official source; only one video's link fills step 3.
// Test-only links: nothing here is served.
describe('isFacebookVideoLink (#3510)', () => {
  it('takes one Facebook video', () => {
    for (const link of [
      'https://www.facebook.com/MontgomeryAL/videos/1234567890/',
      'https://www.facebook.com/MontgomeryAL/videos/council-meeting/1234567890',
      'https://www.facebook.com/watch?v=1234567890',
      'https://www.facebook.com/reel/1234567890',
      'https://fb.watch/abcDEF12/',
    ])
      expect(isFacebookVideoLink(link), link).toBe(true)
  })
  it('refuses a page, a post, another site or nothing', () => {
    for (const link of [
      'https://www.facebook.com/MontgomeryAL',
      'https://www.facebook.com/MontgomeryAL/posts/987',
      'https://www.youtube.com/watch?v=abcdefghijk',
      'not a link',
      null,
    ])
      expect(isFacebookVideoLink(link), String(link)).toBe(false)
  })
})
