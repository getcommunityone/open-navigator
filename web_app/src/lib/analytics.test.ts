import { describe, expect, it } from 'vitest'
import { cleanParams, shouldLoadAnalytics } from './analytics'

describe('analytics (#2323)', () => {
  it('keeps only known keys with short coded values', () => {
    expect(cleanParams({ topic: 'data-centers', state_code: 'al', action: 'meeting_source' })).toEqual({ topic: 'data-centers', state_code: 'AL', action: 'meeting_source' })
  })

  it('drops unknown keys, free text and anything that looks like a phone or email', () => {
    const p = cleanParams({ message: 'Call Mom at 205-555-0100', item_id: 'someone@example.com', method: 'sms', content_type: 'a'.repeat(80) } as never)
    expect(p).toEqual({ method: 'sms' })
    expect(cleanParams({ item_id: '+1 (205) 555-0100' })).toEqual({})
  })

  it('keeps booleans and drops a malformed state code', () => {
    expect(cleanParams({ for_someone_else: true, state_code: 'Alabama' })).toEqual({ for_someone_else: true })
  })

  it('never loads on localhost, or when the browser asks not to be tracked', () => {
    expect(shouldLoadAnalytics({ hostname: 'www.communityone.com', doNotTrack: null, gpc: false })).toBe(true)
    expect(shouldLoadAnalytics({ hostname: 'localhost', doNotTrack: null, gpc: false })).toBe(false)
    expect(shouldLoadAnalytics({ hostname: '127.0.0.1', doNotTrack: null, gpc: false })).toBe(false)
    expect(shouldLoadAnalytics({ hostname: 'www.communityone.com', doNotTrack: '1', gpc: false })).toBe(false)
    expect(shouldLoadAnalytics({ hostname: 'www.communityone.com', doNotTrack: null, gpc: true })).toBe(false)
  })
})
