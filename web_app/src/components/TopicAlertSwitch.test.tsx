// #3578: topic alerts. The topic follow button says it before the click; once followed, the story page and Settings →
// Following show the server's on/off setting; "Follow a place…" when the reader follows no place; the email settings
// panel; GA fires only after the server confirms.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  value: { isAuthenticated: false, isLoading: false, login: (() => {}) as (p: string, r?: string) => void },
}))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

const calls = vi.hoisted(() => ({ list: [] as { method: string; url: string; body?: unknown }[] }))
vi.mock('../lib/api', () => ({
  default: {
    get: vi.fn(async (url: string) => {
      calls.list.push({ method: 'GET', url })
      if (url === '/me/email-prefs') return { data: { alert_frequency: 'weekly', all_off: false } }
      return { data: { follows: [] } }
    }),
    put: vi.fn(async (url: string, body?: object) => {
      calls.list.push({ method: 'PUT', url, body })
      return { data: { alert_frequency: 'weekly', all_off: false, ...body, changed: true } }
    }),
  },
}))

const ga = vi.hoisted(() => ({ events: [] as { name: string; params: unknown }[] }))
vi.mock('../lib/analytics', () => ({
  track: (name: string, params: unknown) => ga.events.push({ name, params }),
}))

import FollowTargetButton, { topicAlertPromise } from './FollowTargetButton'
import TopicAlertSwitch, { FOLLOW_A_PLACE, topicAlertLabel } from './TopicAlertSwitch'
import EmailPrefsPanel from './settings/EmailPrefsPanel'
import SettingsFollowing from './settings/SettingsFollowing'
import { followKeys, reportSubscribe, type FollowItem, type FollowState } from '../lib/follows'
import { emailPrefsKey, reportEmailPrefs, saveEmailPrefs } from '../lib/emailPrefs'

/** Whether the radio input with this value is the checked one. */
function radioChecked(html: string, value: string): boolean {
  const tag = html.match(new RegExp(`<input[^>]*value="${value}"[^>]*>`))?.[0] ?? ''
  return tag.includes('checked=""')
}

function render(ui: ReactElement, seed?: (qc: QueryClient) => void): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed?.(qc)
  return renderToStaticMarkup(
    <MemoryRouter>
      <QueryClientProvider client={qc}>{ui}</QueryClientProvider>
    </MemoryRouter>,
  )
}

const place: FollowItem = {
  target_type: 'place',
  target_id: 'test_place_al',
  label: 'Testville',
  url: '/jurisdiction/test_place_al/meetings',
  created_at: null,
  notify: true,
}

beforeEach(() => {
  auth.value = { isAuthenticated: false, isLoading: false, login: () => {} }
  calls.list.length = 0
  ga.events.length = 0
})

describe('the topic follow button says it before the click', () => {
  it('Follow, then the alerts line, tied to the button', () => {
    const html = render(<FollowTargetButton targetType="topic" targetId="data-centers" name="Data centers" />)
    expect(html).toContain('>Follow<')
    expect(html).toContain('· you&#x27;ll get an alert when an agenda in a place you follow lists data centers')
    expect(html).toContain('aria-describedby="follow-email-topic-data-centers"')
  })

  it('names the topic, or says "this topic" without a name', () => {
    expect(topicAlertPromise(null)).toBe("you'll get an alert when an agenda in a place you follow lists this topic")
    // #4566: mid-sentence in lower case, keeping a name's own capitals.
    expect(topicAlertPromise('ICE detainers')).toBe("you'll get an alert when an agenda in a place you follow lists ICE detainers")
  })

  it('once followed: the switch with the server setting, and no promise', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<FollowTargetButton targetType="topic" targetId="data-centers" name="Data centers" />, (qc) => {
      qc.setQueryData(followKeys.mine('topic', 'data-centers'), true)
      qc.setQueryData(followKeys.notify('topic', 'data-centers'), true)
      qc.setQueryData(followKeys.list('place'), [place])
    })
    expect(html).toContain('>Following<')
    expect(html).not.toContain('you&#x27;ll get')
    expect(html).toContain('Alerts for Data centers: <strong>on</strong>')
    expect(html).not.toContain(FOLLOW_A_PLACE)
  })
})

describe('the topic alerts switch', () => {
  it('shows nothing until the server setting is known', () => {
    expect(render(<TopicAlertSwitch targetId="data-centers" name="Data centers" />)).toBe('')
  })

  it('a reader who follows no place is told to follow one, only once the server says so', () => {
    const none = render(<TopicAlertSwitch targetId="data-centers" name="Data centers" on />, (qc) =>
      qc.setQueryData(followKeys.list('place'), []),
    )
    expect(none).toContain(FOLLOW_A_PLACE)
    expect(none).toContain('href="/jurisdictions"')
    const unknown = render(<TopicAlertSwitch targetId="data-centers" name="Data centers" on />)
    expect(unknown).not.toContain(FOLLOW_A_PLACE)
    const off = render(<TopicAlertSwitch targetId="data-centers" name="Data centers" on={false} />, (qc) =>
      qc.setQueryData(followKeys.list('place'), []),
    )
    expect(off).toContain(': <strong>off</strong>')
    expect(off).not.toContain(FOLLOW_A_PLACE)
  })

  it('labels the switch with the topic', () => {
    expect(topicAlertLabel('Data centers')).toBe('Alerts for Data centers')
  })
})

describe('Settings → Following', () => {
  it('a Topics tab, and the email settings above the tabs', () => {
    const topics: FollowItem[] = [
      { target_type: 'topic', target_id: 'data-centers', label: 'Data centers', url: '/stories/data-centers', created_at: null, notify: true },
    ]
    const html = render(<SettingsFollowing />, (qc) => {
      qc.setQueryData(followKeys.list('topic'), topics)
      qc.setQueryData(emailPrefsKey, { alert_frequency: 'weekly', all_off: false })
    })
    expect(html).toContain('Topics (1)')
    expect(html).toContain('data-testid="email-prefs"')
  })
})

describe('the email settings panel', () => {
  it('shows nothing until the server settings are known', () => {
    expect(render(<EmailPrefsPanel />)).toBe('')
  })

  it('weekly by default, with all email on', () => {
    const html = render(<EmailPrefsPanel />, (qc) => qc.setQueryData(emailPrefsKey, { alert_frequency: 'weekly', all_off: false }))
    expect(radioChecked(html, 'weekly')).toBe(true)
    expect(radioChecked(html, 'daily')).toBe(false)
    expect(html).toContain('In a separate email on days with something new')
    expect(html).toContain('Email from CommunityOne Navigator: <strong>on</strong>')
  })

  it('all email off: the choice is disabled and the reader is told their settings are kept', () => {
    const html = render(<EmailPrefsPanel />, (qc) => qc.setQueryData(emailPrefsKey, { alert_frequency: 'daily', all_off: true }))
    expect(html).toContain('<fieldset class="mb-3" disabled=""')
    expect(radioChecked(html, 'daily')).toBe(true)
    expect(html).toContain('All email is off.')
  })

  it('PUT /me/email-prefs sends only the change', async () => {
    await saveEmailPrefs({ alert_frequency: 'daily' })
    expect(calls.list).toEqual([{ method: 'PUT', url: '/me/email-prefs', body: { alert_frequency: 'daily' } }])
  })
})

describe('GA', () => {
  it('a new topic follow with alerts on fires subscribe for the topic and for topic_alert (no id)', () => {
    const state: FollowState = {
      target_type: 'topic',
      target_id: 'data-centers',
      following: true,
      follower_count: 1,
      created: true,
      weekly_email: false,
      topic_alerts: true,
    }
    reportSubscribe(state)
    reportSubscribe({ ...state, created: false })
    reportSubscribe({ ...state, target_id: 'housing', topic_alerts: false })
    expect(ga.events).toEqual([
      { name: 'follow', params: { content_type: 'topic', item_id: 'data-centers' } },
      { name: 'set_alert', params: { content_type: 'topic' } },
      { name: 'follow', params: { content_type: 'topic', item_id: 'housing' } },
    ])
  })

  it('stopping all email in Settings is unsubscribe all_email, only when the server says it changed', () => {
    reportEmailPrefs({ all_off: true }, { alert_frequency: 'weekly', all_off: true, changed: true })
    reportEmailPrefs({ all_off: true }, { alert_frequency: 'weekly', all_off: true, changed: false })
    reportEmailPrefs({ all_off: false }, { alert_frequency: 'weekly', all_off: false, changed: true })
    reportEmailPrefs({ alert_frequency: 'daily' }, { alert_frequency: 'daily', all_off: false, changed: true })
    expect(ga.events).toEqual([{ name: 'unsubscribe', params: { content_type: 'all_email' } }])
  })
})
