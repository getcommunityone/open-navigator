// The words that tie one of a meeting's topics to its decisions and transcript (#5835). Open Publica gives a topic and its
// share of the conversation, never the minutes it covers, so the page can only show where the topic's own words are used:
// "Zoning And Land Use" is "zoning" or "land use". The reader always sees which words were looked for.

/** General words after a topic's subject: "Personnel Matters" is looked for as "personnel". */
const TAIL = /^(?:analysis|awareness|issues|management|matters|ordinances?|planning|policy|policies|preservation|programs?|promotion|protection|regulations?|rights|safety|services|welfare)$/
/** Too general to look for alone, so "Public Safety" stays "public safety". */
const VAGUE = /^(?:business|capital|city|community|environmental|facility|family|general|human|master|neighborhood|property|public|social|pending)$/

/** A topic's name in our own case: "Zoning And Land Use" is "Zoning and Land Use". */
export function topicName(topic: string): string {
  return topic.trim().replace(/\s+/g, ' ').replace(/ (And|Of|For|The|In|To) (?=\S)/g, (w) => w.toLowerCase())
}

/** One topic, however it is written: letter case, spacing, hyphens and "&" don't make it another one. */
export function topicKey(topic: string): string {
  return topicName(topic.replace(/[-_]+/g, ' ').replace(/&/g, ' and ')).toLowerCase()
}

/** The words looked for: each part of the topic's name, without the general word at its end. */
export function topicWords(topic: string): string[] {
  const parts = topicKey(topic).split(/\s*(?:,|\/|\band\b)\s*/)
  const words = parts.map((part) => {
    const w = part.split(/[^\p{L}\p{N}']+/u).filter(Boolean)
    while (w.length > 1 && TAIL.test(w[w.length - 1])) {
      const rest = w.slice(0, -1)
      if (rest.length === 1 && (VAGUE.test(rest[0]) || w[w.length - 1] === 'planning')) break
      w.pop()
    }
    return w.join(' ')
  })
  return [...new Set(words)].filter((w) => w.length > 2)
}

/** “zoning” or “land use”. */
export function sayWords(words: readonly string[]): string {
  const said = words.map((w) => `“${w}”`)
  return said.length > 1 ? `${said.slice(0, -1).join(', ')} or ${said[said.length - 1]}` : (said[0] ?? '')
}

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** Words that also count when joined to one of these: "rezoning" is zoning. Any other longer word is another word. */
const JOINED: Record<string, string> = { zoning: 're|up|down', water: 'storm|waste|ground', housing: 're' }

/** One word or phrase as a pattern: singular or plural, "short-term" or "short term", "rezoning" for "zoning", and
 *  "homeless" for "homelessness". */
function phrase(words: string): string {
  const w = words.split(' ')
  const last = w[w.length - 1]
  const end = /ies$/.test(last)
    ? `${esc(last.slice(0, -3))}(?:y|ies)`
    : /^homeless(?:ness)?$/.test(last)
      ? 'homeless(?:ness)?'
      : `${esc(last.length > 3 ? last.replace(/([^s])s$/, '$1') : last)}(?:e?s)?`
  // It starts where a word starts: "culture" is not in "agriculture".
  return `\\b${JOINED[w[0]] ? `(?:${JOINED[w[0]]})?` : ''}${[...w.slice(0, -1).map(esc), end].join('[\\s-]+')}\\b`
}

/** Where the words stand in one line, as [start, end) pairs. */
export type Marks = [number, number][]

/**
 * Where a topic's words stand in each line; null for a line that has none. With `across`, a phrase may run from one line
 * to the next, as captions cut it ("the land" / "use plan"), and is marked in both.
 */
export function findWords(lines: readonly string[], words: readonly string[], across = false): (Marks | null)[] {
  const out: (Marks | null)[] = lines.map(() => null)
  if (words.length === 0) return out
  const re = new RegExp(words.map(phrase).join('|'), 'giu')
  if (!across) return lines.map((l) => {
    const marks = [...l.matchAll(re)].map((m): [number, number] => [m.index, m.index + m[0].length])
    return marks.length > 0 ? marks : null
  })
  const starts: number[] = []
  let at = 0
  for (const l of lines) {
    starts.push(at)
    at += l.length + 1
  }
  let i = 0
  for (const m of lines.join(' ').matchAll(re)) {
    const end = m.index + m[0].length
    while (i + 1 < lines.length && starts[i + 1] <= m.index) i += 1
    for (let j = i; j < lines.length && starts[j] < end; j += 1) {
      const from = Math.max(0, m.index - starts[j])
      const to = Math.min(lines[j].length, end - starts[j])
      if (to > from) (out[j] ??= []).push([from, to])
    }
  }
  return out
}
