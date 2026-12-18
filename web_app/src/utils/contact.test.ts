import { describe, expect, it } from 'vitest'
import { CONTACT_EMAIL, closeChatTarget, contactMailto } from './contact'

describe('contactMailto (#860)', () => {
  it('is a plain mailto without a subject', () => {
    expect(contactMailto()).toBe(`mailto:${CONTACT_EMAIL}`)
    expect(contactMailto('   ')).toBe(`mailto:${CONTACT_EMAIL}`)
  })

  it('encodes the subject', () => {
    expect(contactMailto('Question about CommunityOne Navigator & meetings')).toBe(
      `mailto:${CONTACT_EMAIL}?subject=Question%20about%20CommunityOne%20Navigator%20%26%20meetings`,
    )
  })

  it('encodes a body after the subject, and leaves an empty body off', () => {
    expect(contactMailto('Hide my name', 'Quote: 12\nPage: /x?a=1&b=2')).toBe(
      `mailto:${CONTACT_EMAIL}?subject=Hide%20my%20name&body=Quote%3A%2012%0APage%3A%20%2Fx%3Fa%3D1%26b%3D2`,
    )
    expect(contactMailto('Hide my name', '  ')).toBe(`mailto:${CONTACT_EMAIL}?subject=Hide%20my%20name`)
  })
})

describe('closeChatTarget (#879)', () => {
  it('goes back when there is in-app history', () => {
    expect(closeChatTarget('a1b2c3')).toBe(-1)
  })

  it('goes home when the chat was the first page opened', () => {
    expect(closeChatTarget('default')).toBe('/')
    expect(closeChatTarget('')).toBe('/')
  })
})
