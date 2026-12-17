/**
 * Our Town Weekly with only an email address (#4251): `api/routes/newsletter.py`. The address goes to our own API in the
 * request body only, never into an address bar, an analytics event or browser storage.
 */
import api from '../lib/api'

/** What the reader agreed to, kept with the sign-up. Change it when the words under the form change. */
export const CONSENT_VERSION = '2026-12-17'

export interface NewsletterConfirmed {
  status: 'subscribed' | 'already'
  jurisdiction_id: string
  name: string
}

/** Whether this server can send the confirmation email. Any failure reads as no, so the page keeps the follow button. */
export async function fetchNewsletterStatus(): Promise<{ available: boolean }> {
  return (await api.get<{ available: boolean }>('/newsletter/status')).data
}

export async function subscribeByEmail(i: { email: string; jurisdictionId: string; website: string }): Promise<void> {
  await api.post('/newsletter/subscribe', { email: i.email, jurisdiction_id: i.jurisdictionId, consent_version: CONSENT_VERSION, website: i.website })
}

/** Null when the link has expired, was used already or isn't ours. */
export async function confirmNewsletter(token: string): Promise<NewsletterConfirmed | null> {
  try {
    return (await api.post<NewsletterConfirmed>('/newsletter/confirm', { token })).data
  } catch (err) {
    const status = (err as { response?: { status?: number } })?.response?.status
    if (status === 410 || status === 422) return null
    throw err
  }
}

const CONFIRMED_KEY = 'on.newsletter.places'

/** The places confirmed in this browser, so a signed-out subscriber isn't asked again. Place ids only. */
export function confirmedPlaces(): string[] {
  try {
    const v: unknown = JSON.parse(window.localStorage.getItem(CONFIRMED_KEY) ?? '[]')
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []
  } catch {
    return []
  }
}

export function rememberConfirmed(jurisdictionId: string): void {
  try {
    window.localStorage.setItem(CONFIRMED_KEY, JSON.stringify([...new Set([...confirmedPlaces(), jurisdictionId])].slice(-50)))
  } catch {
    // Storage is off: the reader may see the form again, which does no harm.
  }
}
