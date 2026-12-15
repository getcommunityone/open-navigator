// #3577: the weekly place paper email. The place follow button says it before the click; once followed, the place
// page and Settings → Following show the server's on/off setting; GA fires only after the server confirms.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  value: { isAuthenticated: false, isLoading: false, login: (() => {}) as (p: string, r?: string) => void },
}))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

const calls = vi.hoisted(() => ({ list: [] as { method: string; url: string; body?: unknown; params?: unknown }[] }))
const listed = vi.hoisted(() => ({ places: [] as unknown[] }))
vi.mock('../lib/api', () => ({
  default: {
    get: vi.fn(async (url: string, config?: { params?: { target_type?: string } }) => {
      calls.list.push({ method: 'GET', url, params: config?.params })
      if (url === '/follows') return { data: { follows: config?.params?.target_type === 'place' ? listed.places : [] } }
      return { data: [] }
    }),
    put: vi.fn(async (url: string, body?: { on: boolean }) => {
      calls.list.push({ method: 'PUT', url, body })
      return { data: { ...(body as object), changed: true } }
    }),
  },
}))

const ga = vi.hoisted(() => ({ events: [] as { name: string; params: unknown }[] }))
vi.mock('../lib/analytics', () => ({
  track: (name: string, params: unknown) => ga.events.push({ name, params }),
}))

import FollowTargetButton, { weeklyEmailPromise } from './FollowTargetButton'
import WeeklyEmailSwitch, { weeklyEmailLabel } from './WeeklyEmailSwitch'
import SettingsFollowing from './settings/SettingsFollowing'
import { followKeys, reportNotify, reportSubscribe, setFollowNotify, type FollowState } from '../lib/follows'

function render(ui: ReactElement, seed?: (qc: QueryClient) => void): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed?.(qc)
  return renderToStaticMarkup(
    <MemoryRouter>
      <QueryClientProvider client={qc}>{ui}</QueryClientProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  auth.value = { isAuthenticated: false, isLoading: false, login: () => {} }
  calls.list.length = 0
  ga.events.length = 0
  listed.places = []
})

describe('the place follow button says it before the click', () => {
  it('signed out: Follow, then the weekly email line, tied to the button', () => {
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" />)
    expect(html).toContain('>Follow<')
    expect(html).toContain("· you&#x27;ll get This week in Testville by email on Mondays")
    expect(html).toContain('aria-describedby="follow-email-place-test_place_al"')
    expect(html).toContain('id="follow-email-place-test_place_al"')
  })

  it('names the place, or says "this place" without a name', () => {
    expect(weeklyEmailPromise('Testville')).toBe("you'll get This week in Testville by email on Mondays")
    expect(weeklyEmailPromise(null)).toBe("you'll get This week in this place by email on Mondays")
  })

  it('a leader follow promises no email', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    for (const [t, id] of [['leader', 'ocd-person/test-0001']] as const) {
      const html = render(<FollowTargetButton targetType={t} targetId={id} />)
      expect(html).not.toContain('by email')
      expect(html).not.toContain('you&#x27;ll get')
      expect(html).not.toContain('role="switch"')
    }
  })

  it('once followed: no promise, and the switch shows the server setting', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" />, (qc) => {
      qc.setQueryData(followKeys.mine('place', 'test_place_al'), true)
      qc.setQueryData(followKeys.notify('place', 'test_place_al'), true)
    })
    expect(html).toContain('>Following<')
    expect(html).not.toContain('you&#x27;ll get')
    expect(html).toContain('role="switch"')
    expect(html).toContain('aria-checked="true"')
    expect(html).toContain('This week in Testville by email on Mondays: <strong>on</strong>')
  })

  it('a list that shows its own switch can turn the built-in one off', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(
      <FollowTargetButton targetType="place" targetId="test_place_al" following emailSwitch={false} compact />,
      (qc) => qc.setQueryData(followKeys.notify('place', 'test_place_al'), true),
    )
    expect(html).not.toContain('role="switch"')
  })
})

describe('the switch', () => {
  it('shows nothing until the server setting is known', () => {
    expect(render(<WeeklyEmailSwitch targetId="test_place_al" name="Testville" />)).toBe('')
  })

  it('off for a place followed before the weekly email existed', () => {
    const html = render(<WeeklyEmailSwitch targetId="test_place_al" name="Testville" on={false} />)
    expect(html).toContain('aria-checked="false"')
    expect(html).toContain(': <strong>off</strong>')
    expect(html).toContain(`aria-label="${weeklyEmailLabel('Testville')}"`)
  })

  it("the page's value wins over a cache another page filled (Settings after an email stop link)", () => {
    const html = render(<WeeklyEmailSwitch targetId="test_place_al" name="Testville" on={false} />, (qc) =>
      qc.setQueryData(followKeys.notify('place', 'test_place_al'), true),
    )
    expect(html).toContain('aria-checked="false"')
  })

  it('stays focusable: aria-disabled while saving, never disabled', () => {
    const html = render(<WeeklyEmailSwitch targetId="test_place_al" name="Testville" on />)
    expect(html).toContain('aria-disabled="false"')
    expect(html).not.toContain('disabled=""')
  })
})

describe('Settings → Following', () => {
  it('lists each followed place with its own switch, from the list', async () => {
    listed.places = [
      { target_type: 'place', target_id: 'test_place_al', label: 'Testville', url: '/jurisdiction/test_place_al/meetings', created_at: null, notify: true },
      { target_type: 'place', target_id: 'test_place_old', label: 'Oldtown', url: '/jurisdiction/test_place_old/meetings', created_at: null, notify: false },
    ]
    const html = render(<SettingsFollowing />, (qc) => qc.setQueryData(followKeys.list('place'), listed.places))
    expect(html).toContain('Places (2)')
    expect(html).toContain('This week in Testville by email on Mondays: <strong>on</strong>')
    expect(html).toContain('This week in Oldtown by email on Mondays: <strong>off</strong>')
    expect(html.match(/role="switch"/g)).toHaveLength(2)
  })
})

describe('the notify call and GA', () => {
  it('PUT /follows/notify sends the place and the new setting', async () => {
    const state = await setFollowNotify('place', 'test_place_al', false)
    expect(calls.list).toEqual([
      { method: 'PUT', url: '/follows/notify', body: { target_type: 'place', target_uid: 'test_place_al', on: false } },
    ])
    expect(state.changed).toBe(true)
  })

  it('a new place follow with the weekly email on fires subscribe for both, the email one with no id', () => {
    const state: FollowState = {
      target_type: 'place',
      target_id: 'test_place_al',
      following: true,
      follower_count: 1,
      created: true,
      weekly_email: true,
      topic_alerts: false,
    }
    reportSubscribe(state, 'AL')
    expect(ga.events).toEqual([
      { name: 'subscribe', params: { content_type: 'place', item_id: 'test_place_al', state_code: 'AL' } },
      { name: 'subscribe', params: { content_type: 'weekly_email' } },
    ])
  })

  it('no weekly_email subscribe when the server says it is off, or for a follow that was already there', () => {
    const base: FollowState = {
      target_type: 'place',
      target_id: 'test_place_al',
      following: true,
      follower_count: 1,
      created: true,
      weekly_email: false,
      topic_alerts: false,
    }
    reportSubscribe(base)
    reportSubscribe({ ...base, created: false, weekly_email: true })
    expect(ga.events).toEqual([{ name: 'subscribe', params: { content_type: 'place', item_id: 'test_place_al' } }])
  })

  it('turning it on is subscribe, off is unsubscribe, a repeat is nothing', () => {
    reportNotify({ target_type: 'place', target_uid: 'test_place_al', on: true, changed: true })
    reportNotify({ target_type: 'place', target_uid: 'test_place_al', on: false, changed: true })
    reportNotify({ target_type: 'place', target_uid: 'test_place_al', on: false, changed: false })
    reportNotify({ target_type: 'topic', target_uid: 'data-centers', on: true, changed: true })
    expect(ga.events).toEqual([
      { name: 'subscribe', params: { content_type: 'weekly_email' } },
      { name: 'unsubscribe', params: { content_type: 'weekly_email' } },
      { name: 'subscribe', params: { content_type: 'topic_alert' } },
    ])
  })
})
