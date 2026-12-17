/**
 * The signed-in reader's alerts on the website (#4295): `GET /me/alerts` and `POST /me/alerts/read`
 * (`api/routes/site_alerts.py`). The header's bell, the one message a visit and the `/alerts` page share one answer.
 *
 * Until the server has answered, or if it can't, nothing is shown in the header: never a guessed count.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Alerts on the website").
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { UpcomingItem, UpcomingKind } from '../api/topicUpcoming'
import api from './api'
import type { components } from './api.types'

export type SiteAlert = components['schemas']['Alert']
export type SiteAlerts = components['schemas']['Alerts']

export const ALERTS_PATH = '/alerts'
export const siteAlertsKey = ['me', 'alerts'] as const

export async function fetchSiteAlerts(): Promise<SiteAlerts> {
  return (await api.get<SiteAlerts>('/me/alerts')).data
}

export async function markAlertsRead(): Promise<void> {
  await api.post('/me/alerts/read')
}

/** The reader's alerts; `userId` keeps one reader's answer from another who signs in on the same page. */
export function useSiteAlerts(userId: number | null | undefined) {
  return useQuery({
    queryKey: [...siteAlertsKey, userId ?? null],
    queryFn: fetchSiteAlerts,
    enabled: userId != null,
    retry: false,
    staleTime: 5 * 60_000,
  })
}

/** Marks them read. The count goes to 0 at once; the rows keep their "New" until the page is opened again. */
export function useMarkAlertsRead(userId: number | null | undefined) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: markAlertsRead,
    onSuccess: () =>
      qc.setQueryData<SiteAlerts>([...siteAlertsKey, userId ?? null], (old) => (old ? { ...old, unread: 0 } : old)),
  })
}

/** "Your alerts, 2 new" for a screen reader; "Your alerts" when none is new. */
export function bellLabel(unread: number): string {
  return unread > 0 ? `Your alerts, ${unread} new` : 'Your alerts'
}

/** The one message of a visit, from the alerts themselves; null when nothing is new. */
export function toastText(alerts: SiteAlerts | undefined): string | null {
  if (!alerts || alerts.unread < 1) return null
  const first = alerts.items.find((a) => a.is_new)
  if (alerts.unread === 1 && first) return `New alert: ${first.topic_name} in ${first.where}`
  return alerts.unread === 1 ? 'You have 1 new alert' : `You have ${alerts.unread} new alerts`
}

/** Where the message stays away: the alerts page itself, and a story, which fills the screen and has its own bottom bar. */
export function toastAllowedOn(pathname: string): boolean {
  return pathname.replace(/\/+$/, '') !== ALERTS_PATH && !pathname.startsWith('/stories/')
}

/** What the calendar and share buttons need (`MeetingActions`), from the alert's own fields. */
export function alertMeeting(a: SiteAlert): UpcomingItem {
  return {
    upcoming_id: String(a.alert_match_id),
    kind: a.kind as UpcomingKind,
    match_basis: a.source_label === 'Official notice' ? 'official_notice' : 'agenda_text',
    date: a.date,
    time: a.time ?? null,
    jurisdiction_name: a.jurisdiction_name ?? null,
    state_code: a.state_code,
    state: null,
    body_name: a.body ?? null,
    title: a.title,
    location: null,
    source_url: a.url,
    source_label: a.source_label,
    matched_text: '',
    prior_meeting_date: null,
    prior_url: null,
    tentative: a.tentative,
  }
}
