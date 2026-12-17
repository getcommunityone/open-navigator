/**
 * The signed-in reader's email settings (#3578): `GET` and `PUT /me/email-prefs` (`api/routes/email_prefs.py`).
 *
 * - `alert_frequency`: `weekly` (the default) puts topic alerts in the Monday email; `daily` sends them in an email of
 *   their own on any day with something new, and none on other days; `site` (#4295) keeps them on the website only.
 * - `all_off`: the reader stopped all email (the same as an email's "Stop all email" link).
 *
 * The settings come only from the server: while they load, or if they can't be loaded, the controls aren't shown. GA
 * `unsubscribe` with `content_type=all_email` fires only after the server says this click stopped all email.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from './api'
import { track } from './analytics'

export type AlertFrequency = 'weekly' | 'daily' | 'site'

export interface EmailPrefs {
  alert_frequency: AlertFrequency
  all_off: boolean
}

export interface EmailPrefsState extends EmailPrefs {
  /** True only when this call changed something. */
  changed: boolean
}

export const emailPrefsKey = ['me', 'email-prefs'] as const

export async function fetchEmailPrefs(): Promise<EmailPrefs> {
  return (await api.get<EmailPrefs>('/me/email-prefs')).data
}

export async function saveEmailPrefs(change: Partial<EmailPrefs>): Promise<EmailPrefsState> {
  return (await api.put<EmailPrefsState>('/me/email-prefs', change)).data
}

/** GA after the server changed the settings: stopping all email is an `unsubscribe` (no id). */
export function reportEmailPrefs(change: Partial<EmailPrefs>, state: EmailPrefsState): void {
  if (state.changed && change.all_off === true && state.all_off) track('unsubscribe', { content_type: 'all_email' })
}

export interface UseEmailPrefs {
  /** The server's settings, or null while unknown (loading, or an error). */
  prefs: EmailPrefs | null
  busy: boolean
  error: boolean
  save: (change: Partial<EmailPrefs>) => void
}

export function useEmailPrefs(enabled = true): UseEmailPrefs {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: emailPrefsKey, queryFn: fetchEmailPrefs, enabled, retry: false, staleTime: 30_000 })
  const m = useMutation({
    mutationFn: (change: Partial<EmailPrefs>) => saveEmailPrefs(change),
    onSuccess: (state, change) => {
      qc.setQueryData<EmailPrefs>(emailPrefsKey, { alert_frequency: state.alert_frequency, all_off: state.all_off })
      reportEmailPrefs(change, state)
    },
  })
  return {
    prefs: q.data ?? null,
    busy: m.isPending,
    error: m.isError,
    save: (change) => m.mutate(change),
  }
}
