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
  // The UI adds its own quote marks: drop the record's stray outer ones, and mark a cut-off end with an ellipsis.
  out = out.replace(/^["“”']+/, '').replace(/([.!?…])?["“”']+$/, '$1').trim()
  if (!/[.!?…]$/.test(plain(out))) out = `${out}…`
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
  return s - transcriptNoise(plain)
}

/** How garbled an auto-transcribed line looks (#2116 review): stray single letters, doubled words, run-together
 * words, broken grammar. 0 is clean; each sign of noise adds 2, so a clean quote outranks a garbled one. */
export function transcriptNoise(text: string): number {
  const plain = text.replace(/<[^>]+>/g, '')
  const words = plain.split(/\s+/).filter(Boolean)
  let n = 0
  n += words.filter((w) => /^[b-hj-zB-HJ-Z]$/.test(w.replace(/[^\w]/g, ''))).length
  for (let i = 1; i < words.length; i++) if (words[i]!.toLowerCase() === words[i - 1]!.toLowerCase() && /^[a-z]+$/i.test(words[i]!)) n += 1
  n += words.filter((w) => /^[a-z]{15,}$/.test(w.replace(/[^\w]/g, ''))).length
  if (/\b(people|they|we|you) has\b|\bkind of marry\b/i.test(plain)) n += 1
  if (/^[a-z]/.test(plain.trim())) n += 1
  return n * 2
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "Oct 13, 2026" from "2026-10-13" (or an ISO timestamp); null when it isn't a real date. */
export function humanDate(v: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v ?? '')
  if (!m) return null
  const mo = Number(m[2])
  if (mo < 1 || mo > 12) return null
  return `${MONTHS[mo - 1]} ${Number(m[3])}, ${m[1]}`
}

/** The date block of a meeting row: { month: "Dec", day: "7" }. */
export function dateParts(v: string): { month: string; day: string; weekday: string } | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v)
  if (!m) return null
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  return { month: MONTHS[d.getMonth()]!, day: String(d.getDate()), weekday: d.toLocaleDateString('en-US', { weekday: 'short' }) }
}

const DATE_WORDS =
  '(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\.? \\d{1,2},? \\d{4}|\\d{1,2}/\\d{1,2}/\\d{2,4}|\\d{4}-\\d{2}-\\d{2})'
const LEAD_DATE = new RegExp(`^\\s*${DATE_WORDS}\\s*[-–—:,]?\\s*`, 'i')
const TRAIL_DATE = new RegExp(`\\s*[-–—:,]?\\s*${DATE_WORDS}\\s*$`, 'i')

/** A meeting title without the date it repeats: "December 7, 2026 Board of Supervisors Meeting" → "Board of
 *  Supervisors meeting". Words are only removed, never added; a title that is only a date comes back unchanged. */
export function stripTitleDate(title: string | null | undefined): string {
  const t = (title ?? '').trim()
  const out = t.replace(LEAD_DATE, '').replace(TRAIL_DATE, '').trim()
  if (!out) return t
  return out.replace(/\bMeeting$/, 'meeting')
}

/**
 * True when every highlighted word in a passage is part of a proper name ("Flock Safety", "Healthcare Authority",
 * "Delaney Property Group") rather than the topic used as a topic. A name-like mark is capitalised, isn't the first
 * word of a sentence, and sits next to another capitalised word.
 */
// Names that contain a topic word but aren't the topic, matched however they're capitalised in a transcript.
const KNOWN_NAMES = [['flock', 'safety'], ['healthcare', 'authority'], ['health', 'care', 'authority']]
const nameRe = (words: string[]) => new RegExp(words.map((w) => `(?:<mark>)?${w}(?:</mark>)?`).join('\\s+'), 'gi')

export function isWeakMatch(raw: string): boolean {
  if (!raw.includes('<mark>')) return false
  const cleaned = KNOWN_NAMES.reduce((t, words) => t.replace(nameRe(words), words.join(' ')), raw)
  if (!cleaned.includes('<mark>')) return true
  const marks = [...cleaned.matchAll(/<mark>(.*?)<\/mark>/g)]
  if (!marks.length) return false
  const plain = cleaned.replace(/<\/?mark>/g, '')
  const words = plain.split(/\s+/)
  const strip = (w: string) => w.replace(/^[^\w]+|[^\w]+$/g, '')
  const isCap = (w: string | undefined) => Boolean(w && /^[A-Z]/.test(strip(w)))
  const sentenceStart = (i: number) => i === 0 || /[.!?:]["'”]?$/.test(words[i - 1] ?? '')
  const markWords = new Set(marks.flatMap((m) => m[1]!.split(/\s+/).map(strip).filter(Boolean)))
  let topical = false
  words.forEach((w, i) => {
    if (!markWords.has(strip(w))) return
    const nameLike = isCap(w) && !sentenceStart(i) && ((isCap(words[i + 1]) && !sentenceStart(i + 1)) || (isCap(words[i - 1]) && !sentenceStart(i - 1)))
    const sentenceName = isCap(w) && sentenceStart(i) && isCap(words[i + 1]) && !markWords.has(strip(words[i + 1] ?? ''))
    if (!nameLike && !sentenceName) topical = true
  })
  return !topical
}

/** The 50 states and DC: the Census "United States" total leaves out Puerto Rico and the island areas. */
export function isUsStateOrDc(fips: string): boolean {
  const n = Number(fips)
  return Number.isInteger(n) && n >= 1 && n <= 56 && ![3, 7, 14, 43, 52].includes(n)
}

/**
 * A national figure built from the state figures, only where adding up is exact (owner, 7 Dec 2026, #2116):
 * counts are summed over the 50 states and DC, and per-capita income is the population-weighted mean (it is
 * aggregate income over total population). A median can't be added up from state medians, so it returns null.
 * Every one of the 51 must have a figure for that year, or there is no total (never a partial sum).
 */
export function nationalAggregate(
  byState: Record<string, Record<string, unknown>> | undefined,
  slug: string,
  format: string,
  year: string,
): { value: number; method: 'sum' | 'weighted' } | null {
  if (!byState) return null
  const at = (r: Record<string, unknown>, s: string) => {
    const v = (r[s] as Record<string, number | null> | undefined)?.[year]
    return typeof v === 'number' && Number.isFinite(v) ? v : null
  }
  const states = Object.entries(byState).filter(([k, r]) => isUsStateOrDc(String((r.GEOID as string) ?? k).slice(0, 2)))
  if (states.length !== 51) return null
  if (format === 'count') {
    let sum = 0
    for (const [, r] of states) { const v = at(r, slug); if (v == null) return null; sum += v }
    return { value: sum, method: 'sum' }
  }
  if (slug === 'per_capita_income') {
    let num = 0, den = 0
    for (const [, r] of states) { const v = at(r, slug); const p = at(r, 'total_population'); if (v == null || p == null) return null; num += v * p; den += p }
    return den > 0 ? { value: num / den, method: 'weighted' } : null
  }
  return null
}

/**
 * A Census place name as a reader says it (#2116 round 13): "Lake View town, Alabama" → { name: "Lake View", kind: "town" },
 * "Cottondale CDP, Alabama" → kind "unincorporated community", "Tuscaloosa County, Alabama" → "Tuscaloosa County".
 */
export function readablePlace(raw: string): { name: string; kind: string | null } {
  let n = raw.replace(/,\s*[A-Z][A-Za-z .]+$/, '').trim()
  const m = /^(.*\S)\s+(city|town|village|borough|CDP|municipality|city and borough)$/.exec(n)
  if (!m) return { name: n, kind: null }
  n = m[1]!
  return { name: n, kind: m[2] === 'CDP' ? 'unincorporated community' : m[2]! }
}
