import { describe, expect, it } from 'vitest'
import { cleanParams, gaEvent, shouldLoadAnalytics } from './analytics'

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

describe('sign-in events (#2595)', () => {
  it('reads a new account as sign_up and a returning one as login, with only the provider', async () => {
    const { authEventFromSearch } = await import('./analytics')
    expect(authEventFromSearch('?token=t&auth=sign_up&auth_method=google')).toEqual({ name: 'sign_up', method: 'google' })
    expect(authEventFromSearch('?state=AL&token=t&auth=login&auth_method=github')).toEqual({ name: 'login', method: 'github' })
  })
  it('sends nothing on an error, without a token, or for an unknown value', async () => {
    const { authEventFromSearch } = await import('./analytics')
    expect(authEventFromSearch('?error=denied&token=t&auth=login&auth_method=google')).toBeNull()
    expect(authEventFromSearch('?auth=login&auth_method=google')).toBeNull()
    expect(authEventFromSearch('?token=t&auth=signup&auth_method=google')).toBeNull()
    expect(authEventFromSearch('?token=t&auth=login&auth_method=me@x.com')).toBeNull()
  })
})

describe('key events are grouped (#4121)', () => {
  it('sends an action as its group, with the action as content_type and the rest kept', () => {
    expect(gaEvent('call_representative', { topic: 'data-centers', state_code: 'al', level: 'local' })).toEqual(['take_action', { topic: 'data-centers', state_code: 'AL', level: 'local', content_type: 'call_representative' }])
    expect(gaEvent('share_public_hearing', { method: 'text', for_someone_else: true })).toEqual(['share_action', { method: 'text', for_someone_else: true, content_type: 'share_public_hearing' }])
    expect(gaEvent('add_to_home_screen')).toEqual(['take_action', { content_type: 'add_to_home_screen' }])
  })
  it('sends every other event under its own name', () => {
    expect(gaEvent('share', { content_type: 'story' })).toEqual(['share', { content_type: 'story' }])
    expect(gaEvent('set_alert', { content_type: 'topic' })).toEqual(['set_alert', { content_type: 'topic' }])
    expect(gaEvent('subscribe_town_newsletter')).toEqual(['subscribe_town_newsletter', {}])
  })
})
