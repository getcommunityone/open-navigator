// Text helpers for the openai design-lab concepts (#2115): clean verbatim passages, whole-word match evidence, numbers.

const FILLER = /(^|[\s,.;:!?(])(?:um+|uh+|uhm|erm|er|ah|hmm+)(?=[\s,.;:!?)]|$)[,]?/gi
const INTERJECTION = /(^|[.!?…]\s+)(?:(?:okay|ok|all right|alright|yep|yeah|oh|exactly|uh-huh|mm-hmm|thank you)[.,!]?\s+)+(?=\S)/gi
/** Brand names whose words are not topic matches: "United Healthcare" (an insurer), "Flock Safety" (the vendor). */
const BRAND_MARKS: [RegExp, string][] = [
  [/(United\s+)<mark>(Health\s?care)<\/mark>/gi, '$1$2'],
  [/(Flock(?:<\/mark>)?\s+)<mark>(Safety)<\/mark>/gi, '$1$2'],
]
export const dropBrandMarks = (s: string) => BRAND_MARKS.reduce((acc, [re, to]) => acc.replace(re, to), s)
const SENTENCE_START = /[.!?]["”’)]?\s+(?=(?:<mark>)?["“]?[A-Z])/g

/** Drop speech filler, ">>" turn markers and stutters; collapse repeated ellipses and spaces. Keeps `<mark>` tags. */
export function scrubSpeech(raw: string): string {
  let s = raw.replace(/\s+/g, ' ')
  s = s.replace(/>>|&gt;&gt;/g, ' ')
  for (let i = 0; i < 2; i++) s = s.replace(FILLER, '$1')
  s = s.replace(/\b([A-Za-z']+)(?:\s+\1\b)+/gi, (m, w: string) => (/^(had|that|is)$/i.test(w) ? m : w))
  s = s.replace(/\b([A-Za-z']+ [A-Za-z']+)(?: \1\b)+/gi, '$1')
  s = s.replace(/(?:\s*(?:\.\s*){3,}|\s*…)+\s*/g, ' … ')
  for (let i = 0; i < 3; i++) s = s.replace(INTERJECTION, '$1')
  s = s.replace(/\s+([,.;:!?])/g, '$1').replace(/,\s*,/g, ',').replace(/\s{2,}/g, ' ')
  s = s.replace(/([.!?])\.+(?=\s|$)/g, '$1').replace(/…\.+/g, '…')
  return dropBrandMarks(s.trim())
}

const plain = (s: string) => s.replace(/<\/?mark>/g, '')

export interface CleanQuote {
  /** The passage with `<mark>` around the matched words, starting at a sentence start. */
  text: string
  /** True when the passage had to start mid-sentence (shown with a leading ellipsis). */
  midStart: boolean
}

/**
 * A quotable passage from a transcript excerpt: filler removed, started at the first sentence start before the first
 * match, ended at the last full sentence or a whole word with an ellipsis. Null when no matched words survive.
 */
export function cleanQuote(raw: string | null | undefined, max = 240): CleanQuote | null {
  if (!raw) return null
  let s = scrubSpeech(raw)
  const firstMark = s.indexOf('<mark>')
  if (firstMark < 0) return null
  let midStart = false
  const startsClean = /^(?:<mark>)?["“]?[A-Z]/.test(s)
  if (!startsClean) {
    let cut = -1
    SENTENCE_START.lastIndex = 0
    for (let m = SENTENCE_START.exec(s); m && m.index < firstMark; m = SENTENCE_START.exec(s)) cut = m.index + m[0].length
    if (cut > 0) s = s.slice(cut)
    else midStart = true
  }
  s = s.replace(/^…\s*/, '')
  const ended = /[.!?]["”’)]?$/.test(plain(s))
  if (plain(s).length > max || !ended) {
    const lastMarkEnd = s.lastIndexOf('</mark>') + '</mark>'.length
    let end = -1
    const re = /[.!?]["”’)]?(?=\s|$)/g
    for (let m = re.exec(s); m; m = re.exec(s)) {
      const at = m.index + m[0].length
      if (at >= lastMarkEnd && plain(s.slice(0, at)).length <= max + 40) {
        end = at
        break
      }
    }
    if (end > 0) s = s.slice(0, end)
    else {
      const words = s.split(' ')
      while (words.length > 4 && plain(words.join(' ')).length > max) words.pop()
      if (!ended) words.pop()
      s = `${words.join(' ').replace(/[,;:–—-]+$/, '')}…`
    }
  }
  s = s.replace(/^["“”\s]+/, '').replace(/["“”\s]+$/, '').replace(/…\.$/, '…')
  if (!s.includes('<mark>')) return null
  if ((s.match(/<mark>/g)?.length ?? 0) > (s.match(/<\/mark>/g)?.length ?? 0)) s += '</mark>'
  return { text: s.charAt(0).toUpperCase() + s.slice(1), midStart }
}

/** Passages that read as talk rather than a statement: several very short sentences in a row. */
const choppy = (t: string) => (plain(t).match(/(?:^|[.!?…]\s)[^.!?…]{1,14}[.!?…]/g)?.length ?? 0) >= 2

/** The best quote of several: whole sentences with no cut inside first, then any sentence start, else the first usable. */
export function bestQuote<T>(rows: T[], get: (row: T) => string | null | undefined): { row: T; quote: CleanQuote } | null {
  let clean: { row: T; quote: CleanQuote } | null = null
  let fallback: { row: T; quote: CleanQuote } | null = null
  for (const row of rows) {
    const q = cleanQuote(get(row))
    if (!q || plain(q.text).length < 50) continue
    if (!q.midStart && !q.text.includes(' … ') && !choppy(q.text)) return { row, quote: q }
    if (!q.midStart && !choppy(q.text)) clean ??= { row, quote: q }
    fallback ??= { row, quote: q }
  }
  return clean ?? fallback
}

/**
 * Keep only `<mark>`s whose words are whole-word matches for the query terms (plurals allowed), so "hospital" never
 * highlights "Hospitality". Returns null when no real match is left: the record should not be shown as evidence.
 */
export function wholeWordMarks(snippet: string | null | undefined, query: string): string | null {
  if (!snippet) return null
  const terms = query
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean)
  let hits = 0
  const out = dropBrandMarks(snippet).replace(/<mark>(.*?)<\/mark>/g, (_m, word: string) => {
    const w = word.toLowerCase().replace(/[^a-z']/g, '')
    const ok = terms.some((t) => w === t || w === `${t}s` || w === `${t}es` || (t.endsWith('y') && w === `${t.slice(0, -1)}ies`))
    if (ok) hits++
    return ok ? `<mark>${word}</mark>` : word
  })
  return hits > 0 ? out : null
}

export const fmtInt = (n: number) => Math.round(n).toLocaleString('en-US')

export function ordinal(n: number): string {
  const s = ['th', 'st', 'nd', 'rd']
  const v = n % 100
  return `${n}${s[(v - 20) % 10] ?? s[v] ?? s[0]}`
}

export const plural = (n: number, one: string, many = `${one}s`) => `${fmtInt(n)} ${n === 1 ? one : many}`

/** "Dec 10" or "Dec 10, 2025" (another year), from an ISO date, without a time-zone shift. */
export function fmtDate(iso: string | null | undefined, withYear = false): string {
  if (!iso) return ''
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  if (!y || !m || !d) return iso
  const dt = new Date(Date.UTC(y, m - 1, d))
  const sameYear = y === new Date().getFullYear()
  return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', ...(withYear || !sameYear ? { year: 'numeric' } : {}), timeZone: 'UTC' })
}

export function weekday(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return new Date(Date.UTC(y!, m! - 1, d!)).toLocaleDateString('en-US', { weekday: 'short', timeZone: 'UTC' })
}
