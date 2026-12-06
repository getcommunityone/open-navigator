/** Verbatim passage cleanup for the design lab (#2118). Markers from the API stay intact. */

const MARK = /<\/?mark>/gi

function plainOf(value: string): string {
  return value.replace(MARK, '')
}

/** Drop transcript arrows and filler, collapse stacked ellipses, and start on a sentence. */
export function cleanQuote(raw: string | null | undefined): string | null {
  if (!raw) return null
  const pieces = raw.split(/(<\/?mark>)/i)
  let text = pieces
    .map((part) => (/^<\/?mark>$/i.test(part) ? part.toLowerCase() : cleanPiece(part)))
    .join('')
  text = text.replace(/(?:\s*(?:…|\.{3})\s*){2,}/g, '… ')
  text = text.replace(/\s{2,}/g, ' ').replace(/\s+([,.;!?])/g, '$1').trim()
  text = startOnSentence(text)
  text = text.replace(/^(?:…|\.{3})\s*/, '').trim()
  const keepMark = /<mark>/i.test(text)
  text = dropLeadIn(text)
  text = longestSentence(text, keepMark) ?? bestFragment(text, keepMark)
  text = startOnSentence(text)
  text = dropLeadIn(text)
  if (keepMark && !/<mark>/i.test(text)) return null
  if (plainOf(text).length < 40) return null
  if (!/[.!?…]["”']?$/.test(plainOf(text).trim())) text = `${text.trim()}…`
  text = keepTopicMarks(text)
  if (!plainOf(text).replace(/[“”"'\s]/g, '')) return null
  return clampQuote(text, 340)
}

/** Drop "Okay." / "All right." openers when a real sentence follows. */
function dropLeadIn(value: string): string {
  let text = value.trim()
  for (let i = 0; i < 4; i += 1) {
    const next = text.replace(/^(?:okay|ok|all right|alright|yeah|yep|yes|well|right|so)\b[.]?\s+/i, '')
    if (next === text) break
    if (!/^[A-Z“"‘']/.test(plainOf(next))) break
    text = next.trim()
  }
  return text
}

/** Prefer one complete sentence over a passage joined by an ellipsis. */
function longestSentence(value: string, keepMark: boolean): string | null {
  const plain = plainOf(value)
  const re = /[A-Z](?:(?!\.{3}|…)[^.!?]){40,}[.!?]/g
  let best: { index: number; length: number } | null = null
  for (const match of plain.matchAll(re)) {
    const length = match[0].length
    const slice = slicePlainEnd(slicePlain(value, match.index ?? 0), length)
    if (keepMark && !/<mark>/i.test(slice)) continue
    if (!best || length > best.length) best = { index: match.index ?? 0, length }
  }
  if (!best) return null
  let out = slicePlainEnd(slicePlain(value, best.index), best.length).trim()
  const open = out.match(/<mark>/gi)?.length ?? 0
  const close = out.match(/<\/mark>/gi)?.length ?? 0
  if (open > close) out += '</mark>'
  if (close > open) out = `<mark>${out}`
  return out
}

/** A passage split by an ellipsis keeps the most complete fragment. */
function bestFragment(value: string, keepMark: boolean): string {
  const parts = splitEllipsis(value).filter((part) => !keepMark || /<mark>/i.test(part))
  if (parts.length < 2) return value
  const score = (part: string) => {
    const plain = plainOf(part).trim()
    let points = Math.min(plain.length, 220)
    if (/^[A-Z“"‘']/.test(plain)) points += 80
    else points -= 200
    if (/[.!?]["”']?$/.test(plain)) points += 60
    if (plain.length < 50) points -= 40
    return points
  }
  const best = parts.slice().sort((a, b) => score(b) - score(a))[0] ?? value
  const open = best.match(/<mark>/gi)?.length ?? 0
  const close = best.match(/<\/mark>/gi)?.length ?? 0
  if (open > close) return `${best}</mark>`
  if (close > open) return `<mark>${best}`
  return best
}

function splitEllipsis(value: string): string[] {
  const parts: string[] = []
  let buf = ''
  let i = 0
  let open = 0
  while (i < value.length) {
    if (value.startsWith('<mark>', i) || value.startsWith('<MARK>', i)) {
      open += 1
      buf += value.slice(i, i + 6)
      i += 6
      continue
    }
    if (value.startsWith('</mark>', i) || value.startsWith('</MARK>', i)) {
      open = Math.max(0, open - 1)
      buf += value.slice(i, i + 7)
      i += 7
      continue
    }
    const ellipsis = value.startsWith('…', i) ? 1 : value.startsWith('...', i) ? 3 : 0
    if (open === 0 && ellipsis) {
      parts.push(buf)
      buf = ''
      i += ellipsis
      continue
    }
    buf += value[i]
    i += 1
  }
  parts.push(buf)
  return parts.map((part) => part.trim()).filter((part) => plainOf(part).length > 0)
}

const TOPIC_WORD = /\b(?:data|centers?|flock|cameras?|plates?|readers?|alpr|property|taxes?|healthcare|health)\b/i

/** Drop a highlight that is not one of the topic words, so "Safety" is not marked for cameras. */
function keepTopicMarks(value: string): string {
  return value.replace(/<mark>([\s\S]*?)<\/mark>/gi, (whole, inner: string) => (TOPIC_WORD.test(inner) ? whole : inner))
}

function cleanPiece(part: string): string {
  return part
    .replace(/>>+/g, ' ')
    .replace(/\b(?:u+h+|u+m+|e+r+|a+h+)\b/gi, ' ')
    .replace(/\s+/g, ' ')
}

function startOnSentence(value: string): string {
  const plain = plainOf(value)
  if (!plain || /^[A-Z“"‘']/.test(plain)) return value
  const next = startOnSentenceAt(value, plain)
  if (/<mark>/i.test(value) && !/<mark>/i.test(next)) return value
  return next
}

function startOnSentenceAt(value: string, plain: string): string {
  const sentence = /[.?!]["”']?\s+[A-Z]/.exec(plain)
  if (sentence) {
    const at = sentence.index + sentence[0].search(/[A-Z]/)
    return slicePlain(value, at)
  }
  const capital = /(?:^|\s)[A-Z]/.exec(plain)
  if (capital && capital.index > 0) {
    const at = capital.index + (plain[capital.index] === ' ' ? 1 : 0)
    return slicePlain(value, at)
  }
  return value
}

function slicePlain(value: string, plainStart: number): string {
  let plain = 0
  let i = 0
  while (i < value.length && plain < plainStart) {
    if (value.startsWith('<mark>', i) || value.startsWith('</mark>', i)) {
      i = value.indexOf('>', i) + 1
      continue
    }
    plain += 1
    i += 1
  }
  let out = value.slice(i).trim()
  const before = value.slice(0, i)
  const open = before.match(/<mark>/g)?.length ?? 0
  const close = before.match(/<\/mark>/g)?.length ?? 0
  if (open > close) out = `<mark>${out}`
  return out
}

function clampQuote(value: string, max: number): string {
  if (plainOf(value).length <= max) return value
  const plain = plainOf(value)
  const window = plain.slice(0, max)
  let end = Math.max(window.lastIndexOf('. '), window.lastIndexOf('? '), window.lastIndexOf('! '))
  if (end >= 40) end += 1
  else end = window.lastIndexOf(' ')
  if (end < 40) return value
  let out = slicePlainEnd(value, end).trim()
  const open = out.match(/<mark>/g)?.length ?? 0
  const close = out.match(/<\/mark>/g)?.length ?? 0
  if (open > close) out += '</mark>'
  return /[.?!]$/.test(plainOf(out)) ? out : `${out}…`
}

function slicePlainEnd(value: string, plainEnd: number): string {
  let plain = 0
  let i = 0
  while (i < value.length && plain < plainEnd) {
    if (value.startsWith('<mark>', i) || value.startsWith('</mark>', i)) {
      i = value.indexOf('>', i) + 1
      continue
    }
    plain += 1
    i += 1
  }
  return value.slice(0, i)
}

/** Whole-word place match, so "Mobile" does not match inside another word. */
export function mentionsPlace(text: string | null | undefined, place: string): boolean {
  if (!text || !place) return false
  const escaped = place.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return new RegExp(`\\b${escaped}\\b`, 'i').test(text)
}
