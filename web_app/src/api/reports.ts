// Reader reports (#4284): POST /api/reports. Types are the generated API types.
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type ReportIn = components['schemas']['ReportIn']
export type ReportKind = ReportIn['kind']
export type ReportRecordType = ReportIn['record_type']
export type ReportedChat = components['schemas']['ChatAnswer']

/** The scope a page keeps in its address. The rest of the query can hold what a reader typed, so it never leaves the page. */
const SCOPE_KEYS = ['state', 'city', 'county', 'scope', 'screen']

export function reportedPage(loc: { pathname: string; search: string }): string {
  const typed = new URLSearchParams(loc.search)
  const kept = new URLSearchParams()
  for (const k of SCOPE_KEYS) {
    const v = typed.get(k)
    if (v) kept.set(k, v)
  }
  const q = kept.toString()
  return loc.pathname + (q ? `?${q}` : '')
}

export async function postReport(report: ReportIn): Promise<boolean> {
  return (await api.post<{ stored: boolean }>('/reports', report)).data.stored
}
