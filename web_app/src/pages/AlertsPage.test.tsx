// #4295: alerts on the website. Test-only answers: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AlertMessage, BellLink } from '../components/AlertBell'
import EmailPrefsPanel from '../components/settings/EmailPrefsPanel'
import { emailPrefsKey } from '../lib/emailPrefs'
import { alertMeeting, siteAlertsKey, toastAllowedOn, toastText, type SiteAlert, type SiteAlerts } from '../lib/siteAlerts'
import AlertsPage, { AlertsList, NOTHING_NOW } from './AlertsPage'

const auth = vi.hoisted(() => ({ value: { user: null as { id: number } | null, isLoading: false, login: vi.fn() } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth.value }))

const alert = (over: Partial<SiteAlert> = {}): SiteAlert => ({
  alert_match_id: 1, topic_slug: 'data-centers', topic_name: 'Data centers', title: 'Regular meeting', where: 'Testville, ZZ',
  body: 'Test City Council', date: '2027-01-05', time: '6:00 PM', tentative: false, url: 'https://agenda.example.test/1',
  is_new: true, kind: 'meeting', state_code: 'ZZ', jurisdiction_name: 'Testville', source_label: 'Agenda', ...over,
})
const answer = (over: Partial<SiteAlerts> = {}): SiteAlerts => ({
  unread: 1, follows_topic: true, follows_place: true, total: 1, items: [alert()], ...over,
})
const html = (el: JSX.Element, seed?: (qc: QueryClient) => void) => {
  const qc = new QueryClient()
  seed?.(qc)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{el}</MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  auth.value = { user: null, isLoading: false, login: vi.fn() }
})

describe('the alerts list', () => {
  it('names the topic, the place, the board, the day and the source, with a calendar action', () => {
    const out = html(<AlertsList data={answer()} />)
    for (const s of ['New', 'href="/stories/data-centers"', 'Testville, ZZ', 'Regular meeting', 'Jan 5, 2027, 6:00 PM', 'Test City Council', 'href="https://agenda.example.test/1"', 'Agenda ↗', 'Add to calendar'])
      expect(out).toContain(s)
    expect(out).not.toContain('may change')
  })

  it('a read alert has no New mark, and an unsure date says so', () => {
    const out = html(<AlertsList data={answer({ unread: 0, items: [alert({ is_new: false, tentative: true, time: null })] })} />)
    expect(out).not.toContain('>New<')
    expect(out).toContain('Jan 5, 2027 (may change)')
  })

  it('says what is still to follow, never an empty list', () => {
    const none = html(<AlertsList data={answer({ follows_topic: false, follows_place: false, items: [], total: 0, unread: 0 })} />)
    expect(none).toContain('Follow a topic and a place')
    expect(none).toContain('href="/your-town"')
    expect(none).toContain('href="/stories"')
    const noPlace = html(<AlertsList data={answer({ follows_place: false, items: [], total: 0, unread: 0 })} />)
    expect(noPlace).toContain('Now follow a place')
    expect(noPlace).not.toContain('href="/stories"')
    expect(html(<AlertsList data={answer({ items: [], total: 0, unread: 0 })} />)).toContain(NOTHING_NOW)
  })

  it('says when there are more than it lists', () => {
    expect(html(<AlertsList data={answer({ total: 140 })} />)).toContain('Showing the soonest 1 of 140.')
  })
})

describe('the alerts page', () => {
  it('signed out: offers sign-in and shows no list', () => {
    vi.stubGlobal('window', { location: { href: 'https://site.example.test/alerts' } })
    const out = html(<AlertsPage />)
    vi.unstubAllGlobals()
    expect(out).toContain('Sign in to see your alerts')
    expect(out).not.toContain('Add to calendar')
  })

  it('shows this reader’s answer, not another reader’s', () => {
    auth.value = { ...auth.value, user: { id: 7 } }
    const seed = (id: number) => (qc: QueryClient) => qc.setQueryData([...siteAlertsKey, id], answer())
    expect(html(<AlertsPage />, seed(7))).toContain('Regular meeting')
    expect(html(<AlertsPage />, seed(8))).not.toContain('Regular meeting')
  })
})

describe('the bell and its message', () => {
  it('says how many are new, and shows no number at zero', () => {
    const two = html(<BellLink unread={2} current={false} />)
    expect(two).toContain('aria-label="Your alerts, 2 new"')
    expect(two).toContain('>2<')
    const zero = html(<BellLink unread={0} current={false} />)
    expect(zero).toContain('aria-label="Your alerts"')
    expect(zero).not.toContain('sh-bell-count')
    expect(html(<BellLink unread={140} current={false} />)).toContain('99+')
  })

  it('names a single new alert, counts several, and is silent when none is new', () => {
    expect(toastText(undefined)).toBeNull()
    expect(toastText(answer({ unread: 0 }))).toBeNull()
    expect(toastText(answer())).toBe('New alert: Data centers in Testville, ZZ')
    expect(toastText(answer({ unread: 3 }))).toBe('You have 3 new alerts')
  })

  it('stays away from a story and from the alerts page', () => {
    expect(toastAllowedOn('/')).toBe(true)
    expect(toastAllowedOn('/stories')).toBe(true)
    expect(toastAllowedOn('/stories/data-centers/alabama')).toBe(false)
    expect(toastAllowedOn('/alerts')).toBe(false)
  })

  it('links to the alerts and can be closed', () => {
    const out = html(<AlertMessage text="You have 3 new alerts" onClose={() => {}} />)
    expect(out).toContain('href="/alerts"')
    expect(out).toContain('aria-label="Close this message"')
  })
})

describe('alert settings', () => {
  it('offers the website only, and says alerts show there anyway', () => {
    const out = html(<EmailPrefsPanel />, (qc) => qc.setQueryData(emailPrefsKey, { alert_frequency: 'site', all_off: false }))
    const picked = out.match(/<input[^>]*type="radio"[^>]*>/g)!.filter((r) => r.includes('checked'))
    expect(picked).toHaveLength(1)
    expect(picked[0]).toContain('value="site"')
    expect(out).toContain('Only on this website, no email')
    expect(out).toContain('Your alerts always show on this website too.')
  })

  it('an official notice keeps its own basis for the calendar and share text', () => {
    expect(alertMeeting(alert({ source_label: 'Official notice' })).match_basis).toBe('official_notice')
    expect(alertMeeting(alert()).match_basis).toBe('agenda_text')
  })
})
