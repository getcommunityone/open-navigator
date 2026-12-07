// Verbatim passages made readable without changing a word that was said: caption filler, speaker-change markers and
// stutters are dropped, and the passage is cut to whole sentences around the matched words.

const FILLER = /(^|[\s,.;])(?:um+|uh+|uh-huh|er|ah|hmm+|mm+)(?=[\s,.;!?]|$)[,]?/gi
const SENTENCE_START = /^(?:I|I'm|I've|I'd|We|We're|We've|Our|My|The|This|That|These|Those|There|It|It's|If|When|What|How|Why|Who|A|An|In|On|At|For|And|But|So|Now|Yes|No|Thank|Thanks|Please|Good|Let|Let's|Can|Could|Would|Should|Do|Does|Is|Are|Was|Were|They|He|She|You|Your|One|Any|All|Some|Each|Every|As|With|Our)\b/

/** True when every `<mark>` sits on whole words: a match inside a longer word ("datacentered") is not a match. */
function wholeWordMarks(s: string): string {
  return s.replace(/<mark>([^<]*)<\/mark>/g, (m, inner: string, offset: number, all: string) => {
    const before = all.slice(0, offset).replace(/<\/?mark>/g, '').slice(-1)
    const after = all.slice(offset + m.length).replace(/<\/?mark>/g, '').slice(0, 1)
    const word = /[A-Za-z0-9]/
    return word.test(before) || word.test(after) ? inner : m
  })
}

const plain = (s: string) => s.replace(/<\/?mark>/g, '')
const hasMark = (s: string) => /<mark>/.test(s)

/** Collapse whitespace, ">>" turn markers, filler words, immediate word repeats ("the the") and runs of ellipses. */
export function tidy(raw: string): string {
  let s = raw.replace(/\s+/g, ' ')
  s = s.replace(/\s*>>\s*/g, ' ')
  s = s.replace(/\[[^\]]{1,40}\]|\((?:inaudible|crosstalk|laughter|applause)\)/gi, ' ')
  s = s.replace(/(^|[\s,.;])(?:mhm|mm-hmm|uh-huh)[.,]?(?=\s|$)/gi, '$1')
  s = s.replace(FILLER, '$1')
  s = s.replace(/\b(\w+)(\s+\1\b)+/gi, '$1')
  s = s.replace(/(?:\s*(?:\.\.\.|…)\s*)+/g, ' … ')
  s = s.replace(/\s+([,.;!?])/g, '$1').replace(/,\s*,/g, ',').replace(/\s+/g, ' ')
  // A mark split by the clean-up ("<mark>data</mark> <mark>centers</mark>") stays two marks; join them for reading.
  s = s.replace(/<\/mark>(\s+)<mark>/g, '$1')
  return s.trim()
}

export interface QuoteOptions {
  maxChars?: number
  /** The text's first character is the start of the record's own sentence (a decision statement), not a cut. */
  startsClean?: boolean
  /** A record whose snippet joins excerpts with "…" (a decision) may quote across the gap; a transcript may not. */
  allowGap?: boolean
  /** The searched words: a mark on any other word ("Properties" for "property tax") is not a match and is unmarked. */
  terms?: string[]
}

function onlyTermMarks(s: string, terms: string[]): string {
  const ok = new Set(terms.flatMap((t) => t.toLowerCase().split(/\s+/)).flatMap((w) => [w, `${w}s`, `${w}es`]))
  return s.replace(/<mark>([^<]*)<\/mark>/g, (m, inner: string, offset: number, all: string) => {
    if (!inner.toLowerCase().split(/\s+/).every((w) => ok.has(w))) return inner
    // Part of a name ("the Healthcare Authority", "Property Group"): the word is there, the subject isn't.
    const after = all.slice(offset + m.length).replace(/<\/?mark>/g, '')
    return /^[A-Z]/.test(inner) && /^\s+(?:[A-Z][a-z]+)/.test(after) ? inner : m
  })
}

/**
 * Words that tie a speaker to a sensitive trait (ethnicity, religion, health, immigration, family, arrest). A passage
 * that says them is not shown as a quote, whoever said it.
 */
const SENSITIVE =
  /\b(?:Chinese|Mexican|Asian|African|Hispanic|Latin[oax]|Black|Native American|Indian|Arab|Jewish|Muslim|Christian|Catholic|Hindu|immigrant|undocumented|illegal alien|deported|cancer|diabetes|disabilit(?:y|ies)|disabled|HIV|pregnan\w*|autis\w*|my (?:son|daughter|child|kids?|wife|husband)|arrested|felony|gay|lesbian|transgender)\b/i

/** Caption errors that read as nonsense: runs of short capitals ("PA AD"), or a sentence that starts lower-case. */
const GARBLED = /\b[A-Z]{2,3} [A-Z]{2,3}\b|[.?!] [a-z]/

/**
 * A clean quote around the matched words, or null when no sentence start precedes a whole-word match (the caller tries
 * another passage rather than showing a mid-sentence fragment). The quote starts at the sentence nearest the match; it
 * ends at a sentence end, or with one ellipsis where the record itself is cut.
 */
export function cleanQuote(raw: string | null | undefined, opts: QuoteOptions = {}): string | null {
  const maxChars = opts.maxChars ?? 260
  if (!raw) return null
  let s = wholeWordMarks(tidy(raw))
  if (opts.terms?.length) s = tidy(onlyTermMarks(s, opts.terms))
  if (!hasMark(s)) return null
  const letters = plain(s).replace(/[^A-Za-z]/g, '')
  if (letters.length && letters.replace(/[^A-Z]/g, '').length / letters.length > 0.6) return null
  const parts = s.split(/(?<=[.?!…])\s+/)
  const words = (p: string) => plain(p).trim().split(/\s+/).filter(Boolean).length
  const isStart = (p: string, i: number) => {
    const t = plain(p).trim()
    if (!t || !/^[A-Z“"]/.test(t)) return false
    if (words(p) < 4 && !hasMark(p)) return false
    return i > 0 || opts.startsClean === true || SENTENCE_START.test(t.replace(/^[“"]/, ''))
  }
  const isEnd = (p: string) => /[.?!]["”]?$/.test(plain(p).trim())
  const markAt = parts.findIndex(hasMark)
  let start = -1
  for (let i = markAt; i >= 0; i--) {
    if (isStart(parts[i]!, i)) {
      start = i
      break
    }
    // Stepping back past a gap in the record would join words that weren't said together.
    if (!opts.allowGap && i > 0 && /…$/.test(plain(parts[i - 1]!).trim())) break
  }
  if (start < 0) return null
  let out = ''
  for (let j = start; j < parts.length; j++) {
    const next = out ? `${out} ${parts[j]}` : parts[j]!
    if (plain(next).length > maxChars) {
      if (!hasMark(out)) {
        // The match lies past the limit from this start: cut the long piece at a word, keeping its mark.
        const cut = next.slice(0, next.lastIndexOf(' ', Math.min(next.length, maxChars + 40)))
        out = hasMark(cut) ? `${cut.replace(/[,;:]$/, '')} …` : ''
      } else if (!isEnd(out)) out = `${out.replace(/[,;:]$/, '')} …`
      break
    }
    out = next
    if (hasMark(out) && isEnd(parts[j]!)) break
    if (!opts.allowGap && /…$/.test(plain(parts[j]!).trim())) {
      if (!hasMark(out)) return null
      break
    }
    if (j === parts.length - 1 && !isEnd(out)) out = `${out.replace(/[,;:]$/, '')} …`
  }
  if (!out || !hasMark(out) || words(out) < 6) return null
  if (SENSITIVE.test(plain(out)) || GARBLED.test(plain(out))) return null
  if ((out.match(/<mark>/g)?.length ?? 0) > (out.match(/<\/mark>/g)?.length ?? 0)) out += '</mark>'
  out = out.replace(/(?:\s*…\s*)+$/, ' …').replace(/…\s+…/g, '…')
  // A cut that leaves a connecting word hanging ("…Nell B., with …") ends on the last whole phrase instead.
  const DANGLING = /[\s,;:]+(?:with|and|or|but|the|a|an|of|to|for|in|on|at|by|from|that|which|who|as|is|was|be)\s+…$/i
  while (DANGLING.test(out)) out = out.replace(DANGLING, ' …')
  return out.replace(/([.?!])\s+…$/, '$1 …')
}

/** The first passage of a list that cleans, with the record it came from. */
export function firstClean<T>(items: T[], text: (t: T) => string | null | undefined, opts?: QuoteOptions): { item: T; quote: string } | null {
  for (const item of items) {
    const q = cleanQuote(text(item), opts)
    if (q) return { item, quote: q }
  }
  return null
}

/** A decision's snippet starts with its own title ("Title. Body …"): drop the repeat so the quote is the record's body. */
export function decisionBody(title: string, description: string | null | undefined): string | null {
  if (!description) return null
  const t = title.trim().replace(/\.$/, '')
  const p = plain(description)
  if (p.toLowerCase().startsWith(t.toLowerCase())) {
    // Walk the marked string until the plain prefix length is consumed.
    let seen = 0
    let i = 0
    while (i < description.length && seen < t.length) {
      if (description.startsWith('<mark>', i)) i += 6
      else if (description.startsWith('</mark>', i)) i += 7
      else {
        i++
        seen++
      }
    }
    let rest = description.slice(i).replace(/^\s*(?:<\/mark>)?\s*[.:]?\s*/, '')
    if (rest.startsWith('</mark>')) rest = rest.slice(7)
    return rest
  }
  return description
}

export const fmtInt = (n: number) => n.toLocaleString('en-US')
export const plural = (n: number, one: string, many = `${one}s`) => `${fmtInt(n)} ${n === 1 ? one : many}`

export function fmtDate(iso: string | null | undefined, opts: Intl.DateTimeFormatOptions = { month: 'short', day: 'numeric', year: 'numeric' }): string {
  if (!iso) return ''
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', opts)
}

/** "Tuscaloosa County" stays; "Anchorage municipality" reads "Anchorage". */
export function placeName(name: string | null | undefined): string {
  return (name ?? '').replace(/\s+(municipality|city and borough|consolidated government \(balance\))$/i, '').trim()
}
