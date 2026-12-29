// #3569: Follow for places, leaders and topics. Real counts or nothing; GA `subscribe` only after the server confirms;
// signed-out readers get a sign-in prompt that returns to the page.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  value: { isAuthenticated: false, isLoading: false, login: (() => {}) as (p: string, r?: string, f?: unknown) => void },
}))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

const calls = vi.hoisted(() => ({ list: [] as { method: string; url: string; body?: unknown; params?: unknown }[] }))
vi.mock('../lib/api', () => ({
  default: {
    get: vi.fn(async (url: string, config?: { params?: unknown }) => {
      calls.list.push({ method: 'GET', url, params: config?.params })
      return { data: url === '/follows' ? { follows: [] } : { target_type: 'place', target_id: 'x', follower_count: 0 } }
    }),
    post: vi.fn(async (url: string, body?: unknown) => {
      calls.list.push({ method: 'POST', url, body })
      return { data: { ...(body as object), following: true, follower_count: 1, created: true } }
    }),
    delete: vi.fn(async (url: string) => {
      calls.list.push({ method: 'DELETE', url })
      return { data: { following: false, follower_count: 0, created: false } }
    }),
  },
}))

const ga = vi.hoisted(() => ({ events: [] as { name: string; params: unknown }[] }))
vi.mock('../lib/analytics', () => ({
  track: (name: string, params: unknown) => ga.events.push({ name, params }),
}))

import FollowTargetButton, { followClickAction, followerLabel, SignInToFollow, WEEKLY_EMAIL_SHORT } from './FollowTargetButton'
import { followKeys, followTarget, reportSubscribe, unfollowTarget, type FollowState } from '../lib/follows'
import { toPeople } from '../pages/PeopleFinder'

function render(ui: ReactElement, seed?: (qc: QueryClient) => void): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed?.(qc)
  return renderToStaticMarkup(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}

beforeEach(() => {
  auth.value = { isAuthenticated: false, isLoading: false, login: () => {} }
  calls.list.length = 0
  ga.events.length = 0
})

describe('FollowTargetButton states', () => {
  it('signed out: shows Follow and no count until the server gives one', () => {
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" />)
    expect(html).toContain('>Follow<')
    expect(html).toContain('aria-label="Follow Testville"')
    expect(html).not.toContain('follower')
  })

  it('names the town once when the button’s own words already say it (#5479)', () => {
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" label="Follow Testville" emailSwitch={false} showCount={false} />)
    expect(html).toContain('>Follow Testville<')
    expect(html).toContain('aria-label="Follow Testville"')
    // A label that doesn't name the target still gets the name after it.
    expect(render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" label="Get Our Town Weekly" />)).toContain(
      'aria-label="Get Our Town Weekly · Testville"',
    )
  })

  it('in a caller’s row, leaves the layout to that row; anywhere else it keeps its own (#5479)', () => {
    const inRow = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" inRow />)
    expect(inRow).toContain('<div class="contents" data-testid="follow-target"><div class="contents">')
    const alone = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" />)
    expect(alone).toContain('<div class="inline-flex flex-col items-start gap-2" data-testid="follow-target"><div class="inline-flex items-center gap-3">')
  })

  it('in a row, says before the click that following turns on the weekly email, in the short words (#5479)', () => {
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" label="Follow Testville" showCount={false} inRow />)
    expect(WEEKLY_EMAIL_SHORT).toBe('Turns on its weekly email')
    expect(html).toContain(`data-testid="follow-email-promise">${WEEKLY_EMAIL_SHORT}</span>`)
    // The button is described by that line, so a screen reader hears it with the button.
    expect(html).toContain('aria-describedby="follow-email-test_place_al"'.replace('follow-email-', 'follow-email-place-'))
    expect(html).toContain('id="follow-email-place-test_place_al"')
  })

  it('in a row, a followed place shows no email line and no switch: the place’s page and Settings hold the switch', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" name="Testville" following showCount={false} inRow />)
    expect(html).toContain('>Following<')
    expect(html).not.toContain('follow-email-promise')
    expect(html).not.toContain('weekly-email-switch')
    // And it asked the server nothing: the page's list said it is followed.
    expect(calls.list).toEqual([])
  })

  it('shows the real count from the server to a signed-in reader', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<FollowTargetButton targetType="place" targetId="test_place_al" />, (qc) =>
      qc.setQueryData(followKeys.count('place', 'test_place_al'), {
        target_type: 'place',
        target_id: 'test_place_al',
        follower_count: 3,
      }),
    )
    expect(html).toContain('3 followers')
  })

  it('signed out: never asks the server for a count', () => {
    render(<FollowTargetButton targetType="place" targetId="test_place_al" />)
    expect(calls.list).toEqual([])
  })

  it('a real zero is shown as zero, and one reads "1 follower"', () => {
    expect(followerLabel(0)).toBe('0 followers')
    expect(followerLabel(1)).toBe('1 follower')
    expect(followerLabel(1200)).toBe('1,200 followers')
  })

  it('signed in and following: shows Following, pressed', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(<FollowTargetButton targetType="leader" targetId="ocd-person/test-0001" name="Pat T." />, (qc) =>
      qc.setQueryData(followKeys.mine('leader', 'ocd-person/test-0001'), true),
    )
    expect(html).toContain('>Following<')
    expect(html).toContain('aria-pressed="true"')
    expect(html).toContain('aria-label="Unfollow Pat T."')
  })

  it('a list can say the reader follows it, with no count shown', () => {
    auth.value = { ...auth.value, isAuthenticated: true }
    const html = render(
      <FollowTargetButton targetType="leader" targetId="ocd-person/test-0001" following showCount={false} compact />,
    )
    expect(html).toContain('>Following<')
    expect(html).not.toContain('follower')
  })

  it('renders nothing without an id', () => {
    expect(render(<FollowTargetButton targetType="place" targetId="" />)).toBe('')
  })

  it('is disabled while sign-in state loads', () => {
    auth.value = { ...auth.value, isLoading: true }
    expect(render(<FollowTargetButton targetType="topic" targetId="data-centers" />)).toContain('disabled=""')
  })
})

describe('clicks', () => {
  it('signed out opens the prompt; signed in follows or unfollows', () => {
    expect(followClickAction(false, false)).toBe('prompt')
    expect(followClickAction(false, true)).toBe('prompt')
    expect(followClickAction(true, false)).toBe('follow')
    expect(followClickAction(true, true)).toBe('unfollow')
  })

  it('the sign-in prompt returns to the page it was opened on', () => {
    const login = vi.fn()
    const back = 'https://navigator.example/jurisdiction/test_place_al/meetings'
    const follow = { type: 'place' as const, id: 'test_place_al', name: 'Testville' }
    const el = SignInToFollow({ who: ' Testville', login, returnTo: back, follow }) as ReactElement<{ children: ReactElement[] }>
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Sign in to follow Testville')
    expect(html).toContain('Continue with Google')
    const buttons = (el.props.children[1] as ReactElement<{ children: ReactElement<{ onClick: () => void }>[] }>).props
      .children
    buttons[0]!.props.onClick()
    // #5593: what was pressed goes with it, and only now.
    expect(login).toHaveBeenCalledWith('google', back, follow)
  })

  it('the prompt itself says what following turns on, before the provider buttons (#5593)', () => {
    const prompt = (type: 'place' | 'topic' | 'leader', verb?: 'subscribe') => {
      const html = renderToStaticMarkup(<SignInToFollow who=" Testville" login={() => {}} returnTo="" verb={verb} follow={{ type, id: 'x', name: 'Testville' }} />)
      return html.slice(0, html.indexOf('<button')).split(/<[^>]*>/).join('')
    }
    expect(prompt('place')).toBe('Sign in to follow Testville. Following it turns on its weekly email, sent on Mondays. You&#x27;ll come back to this page.')
    expect(prompt('topic')).toContain('Following it turns on its alerts')
    expect(prompt('place', 'subscribe')).toContain('Signing in follows Testville and turns on its weekly email.')
    // An official has no email: nothing is promised.
    expect(prompt('leader')).toBe('Sign in to follow Testville. You&#x27;ll come back to this page.')
  })
})

describe('follows API calls', () => {
  it('follow posts the stable id; unfollow sends it as a query', async () => {
    await followTarget('leader', 'ocd-person/test-0001')
    await unfollowTarget('leader', 'ocd-person/test-0001')
    expect(calls.list[0]).toEqual({
      method: 'POST',
      url: '/follows',
      body: { target_type: 'leader', target_id: 'ocd-person/test-0001' },
    })
    expect(calls.list[1]).toEqual({
      method: 'DELETE',
      url: '/follows?target_type=leader&target_id=ocd-person%2Ftest-0001',
    })
    expect(calls.list.some((c) => c.url.includes('/social/follow/leader'))).toBe(false)
  })
})

describe('GA subscribe', () => {
  const state = (created: boolean): FollowState => ({
    target_type: 'place',
    target_id: 'test_place_al',
    following: true,
    follower_count: 1,
    created,
    weekly_email: false,
    topic_alerts: false,
  })

  it('fires once the server confirms a new follow', () => {
    reportSubscribe(state(true), 'AL')
    expect(ga.events).toEqual([
      { name: 'follow', params: { content_type: 'place', item_id: 'test_place_al', state_code: 'AL' } },
    ])
  })

  it('does not fire for a follow that was already there', () => {
    reportSubscribe(state(false), 'AL')
    expect(ga.events).toEqual([])
  })
})

describe('People Finder (#3569)', () => {
  const result = (id: string | undefined, name: string) => ({ title: name, metadata: { id, name, state_code: 'AL' } })

  it('keys each card by the official id, not its place in the list', () => {
    const a = result('ocd-membership/a', 'Ann A.')
    const b = result('ocd-membership/b', 'Bo B.')
    expect(toPeople([a, b]).map((p) => p.id)).toEqual(['ocd-membership/a', 'ocd-membership/b'])
    expect(toPeople([b, a]).map((p) => p.id)).toEqual(['ocd-membership/b', 'ocd-membership/a'])
    expect(toPeople([a])[0]!.stateCode).toBe('AL')
  })

  it('shows the government or body each official serves, not the state (#4353)', () => {
    const at = (jurisdiction?: string) =>
      toPeople([{ metadata: { id: 'a', name: 'Ann A.', state: 'Alabama', jurisdiction } }])[0]!.organization
    expect(at('Auburn Government')).toBe('Auburn')
    expect(at('Office of the Governor')).toBe('Office of the Governor')
    expect(at()).toBe('Alabama')
  })

  it('leaves out a result with no id rather than inventing one', () => {
    expect(toPeople([result(undefined, 'No Id'), result('  ', 'Blank')])).toEqual([])
  })

  it('has no random numbers and no list-position ids in the page source', () => {
    const src = readFileSync(resolve(__dirname, '../pages/PeopleFinder.tsx'), 'utf8')
    expect(src).not.toMatch(/Math\.random/)
    expect(src).not.toMatch(/index \+ 1/)
    expect(src).not.toMatch(/initialCount/)
  })
})
