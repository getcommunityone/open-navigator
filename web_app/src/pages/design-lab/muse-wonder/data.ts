// Muse Wonder design lab — non-component shared data and helpers (#2116).
import { useSearchParams } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { excerptAroundMark } from '../../../lib/highlight'

export const MODEL = 'muse-wonder'
export const base = (concept: string) => `/design-lab/${MODEL}/${concept}`

/** How the scope reads inside a sentence: "in the United States", never "in National". */
export const placePhrase = (state: string | null, city: string | null) => (city && state ? `${city}, ${state}` : state ? (STATE_CODE_TO_NAME[state] ?? state) : 'the United States')

/**
 * Clean a verbatim passage for display: no ">>", no filler words, no repeated ellipses, no mid-sentence start.
 * Picks the first sentence that carries the <mark> evidence and opens with a capital, so the quote is both the
 * match evidence and a clean sentence. Words are never added; filler tokens and stray ellipses are removed.
 */
export function cleanSnippet(raw: string | null | undefined): string {
  if (!raw) return ''
  let t = raw.replace(/\s+/g, ' ').trim()
  t = t.replace(/>>+/g, '')
  t = t.replace(/\b(?:um+|uh+|erm+)\b[.,]?/gi, '')
  t = t.replace(/(\.\.\.|…)+/g, '…')
  t = t.replace(/\s+([,.!?;:])/g, '$1').replace(/\s+/g, ' ').trim()
  const plain = (s: string) => s.replace(/<[^>]+>/g, '').replace(/^…\s*/, '').trim()
  const guarded = t.replace(/(\d)\.(\d)/g, '$1\uE000$2')
  const sentences = (guarded.match(/[^.!?]+[.!?]+["'”]?|[^.!?]+$/g) ?? [guarded]).map((s) => s.split('\uE000').join('.'))
  const withMark = sentences.filter((s) => s.includes('<mark>'))
  const capitalMarked = withMark.filter((s) => /^[A-Z0-9"“]/.test(plain(s)) && plain(s).length >= 40)
  const pick = (capitalMarked.length ? capitalMarked.reduce((a, b) => (plain(b).length > plain(a).length ? b : a)) : undefined) ?? withMark.find((s) => /^[A-Z0-9"“]/.test(plain(s))) ?? withMark[0] ?? sentences.find((s) => /^[A-Z]/.test(plain(s))) ?? sentences[0] ?? t
  let out = (pick ?? t).replace(/^…\s*/, '').trim()
  if (plain(out).length > 240) out = excerptAroundMark(out, 220).replace(/^…\s*/, '').trim()
  return out
}

export interface TopicDef { id: string; label: string; topicId?: number; search?: string }
export const TOPICS: TopicDef[] = [
  { id: 'data-centers', label: 'Data centers', topicId: 100001 },
  { id: 'license-plate-readers', label: 'Flock cameras', topicId: 100004 },
  { id: 'taxes', label: 'Local taxes', search: 'property tax' },
  { id: 'healthcare', label: 'Healthcare', search: 'healthcare' },
  { id: 'water-fluoridation', label: 'Water fluoridation', topicId: 100002 },
  { id: 'short-term-rentals', label: 'Short-term rentals', topicId: 100003 },
]

export const STORY_DEFS: TopicDef[] = [TOPICS[0], TOPICS[1], TOPICS[2], TOPICS[3]]


export interface LabScope { state: string | null; city: string | null; label: string; level: 'city' | 'state' | 'national' }
export function useLabScope(): LabScope & { sp: URLSearchParams; setScope: (s: string | null, c: string | null) => void; withScope: (path: string) => string } {
  const [sp, setSp] = useSearchParams()
  const state = sp.get('state')?.toUpperCase() || null
  const city = state ? sp.get('city') : null
  const label = city && state ? `${city}, ${state}` : state ? (STATE_CODE_TO_NAME[state] ?? state) : 'National'
  const setScope = (s: string | null, c: string | null) => {
    const next = new URLSearchParams(sp)
    if (s) next.set('state', s); else next.delete('state')
    if (s && c) next.set('city', c); else next.delete('city')
    setSp(next, { preventScrollReset: true })
  }
  const withScope = (path: string) => {
    const q = new URLSearchParams()
    if (state) q.set('state', state)
    if (state && city) q.set('city', city)
    const qs = q.toString()
    return qs ? `${path}?${qs}` : path
  }
  return { state, city, label, level: city ? 'city' : state ? 'state' : 'national', sp, setScope, withScope }
}

/** Score a cleaned passage as a display quote: whole sentence, capital start, ends with punctuation, carries evidence. */
export function quoteScore(cleaned: string): number {
  const plain = cleaned.replace(/<[^>]+>/g, '').trim()
  let s = 0
  if (/^[A-Z0-9"“]/.test(plain)) s += 2
  if (/[.!?]["'”]?$/.test(plain)) s += 2
  if (plain.length >= 60 && plain.length <= 230) s += 2
  else if (plain.length >= 35) s += 1
  if (cleaned.includes('<mark>')) s += 2
  if (/^(I['’]m going to talk|To clarify|Light Manufacturing in order)/i.test(plain)) s -= 2
  return s
}
