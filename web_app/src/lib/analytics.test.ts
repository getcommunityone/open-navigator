import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { cleanParams, gaEvent, shouldLoadAnalytics, track } from './analytics'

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

describe('a finished sign-in is counted once, and GA never sees its token (#4306)', () => {
  it('sends sign_up for a new account and login for an existing one, with only the provider', async () => {
    const { trackAuthReturn } = await import('./analytics')
    const sent: unknown[][] = []
    vi.stubGlobal('window', { __gaOn: true, gtag: (...a: unknown[]) => sent.push(a) })
    expect(trackAuthReturn('?token=secret&auth=sign_up&auth_method=google')).toBe('sign_up')
    expect(trackAuthReturn('?token=secret&auth=login&auth_method=google')).toBe('login')
    expect(trackAuthReturn('?error=denied')).toBeNull()
    expect(sent).toEqual([['event', 'sign_up', { method: 'google' }], ['event', 'login', { method: 'google' }]])
    vi.unstubAllGlobals()
  })
  /** Runs index.html's own GA script on an address, and says whether GA loaded or is held. */
  const loadAt = (search: string, pathname = '/') => {
    const html = readFileSync(new URL('../../index.html', import.meta.url), 'utf8')
    const script = /<script>\s*(\(function \(\) \{\s*var id = 'G-[\s\S]*?\}\)\(\);)/.exec(html)![1]!
    const loaded: unknown[] = []
    const win: Record<string, unknown> = {}
    const doc = { createElement: () => ({}), head: { appendChild: (s: unknown) => loaded.push(s) } }
    new Function('window', 'document', 'location', 'navigator', script)(win, doc, { hostname: 'www.communityone.com', search, pathname }, {})
    return { win, loaded }
  }
  it('holds GA on the sign-in return until the address is clean, and starts it once', async () => {
    const { startHeldAnalytics } = await import('./analytics')
    expect(loadAt('').loaded).toHaveLength(1)
    const { win, loaded } = loadAt('?state=AL&token=secret&auth=login&auth_method=google')
    expect(loaded).toHaveLength(0)
    vi.stubGlobal('window', win)
    startHeldAnalytics()
    startHeldAnalytics()
    expect(loaded).toHaveLength(1)
    vi.unstubAllGlobals()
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

describe('each kind of action under its own name, and reach (#4253)', () => {
  const sentBy = (run: () => void): [string, Record<string, unknown>][] => {
    const out: [string, Record<string, unknown>][] = []
    vi.stubGlobal('window', { __gaOn: true, gtag: (_: string, name: string, p: Record<string, unknown>) => out.push([name, p]) })
    run()
    vi.unstubAllGlobals()
    return out
  }
  it('sends the group first, as before, then the kind', () => {
    expect(sentBy(() => track('call_representative', { state_code: 'al' }))).toEqual([
      ['take_action', { state_code: 'AL', content_type: 'call_representative' }],
      ['call_official', { state_code: 'AL', content_type: 'call_representative' }],
    ])
    expect(sentBy(() => track('email_representative')).map((e) => e[0])).toEqual(['take_action', 'email_official'])
    expect(sentBy(() => track('ask_city')).map((e) => e[0])).toEqual(['take_action', 'ask_city'])
    expect(sentBy(() => track('add_public_hearing')).map((e) => e[0])).toEqual(['take_action', 'add_to_calendar'])
  })
  it('sends one event for everything else', () => {
    for (const name of ['add_to_home_screen', 'add_ai_assistant', 'share_representative', 'share_public_hearing', 'contact_shelter', 'follow', 'subscribe_town_newsletter'] as const) {
      expect(sentBy(() => track(name))).toHaveLength(1)
    }
  })
  it('reach carries the kind of page and action, never an id or a name', () => {
    expect(cleanParams({ record_type: 'decision', action_type: 'officials', method: 'bar' })).toEqual({ record_type: 'decision', action_type: 'officials', method: 'bar' })
    expect(cleanParams({ record_type: 'Walt Maddox', action_type: 'me@example.org' })).toEqual({})
  })
})
