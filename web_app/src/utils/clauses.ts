// Headline clauses without zeros (#1134): a title never says "0 asked a question". Clauses with a count of 0 are dropped
// and the rest are joined the way a person writes them ("2 spoke for it and 1 against").

/** "a", "a and b", "a, b and c"; "" for none. */
export function joinClauses(parts: string[]): string {
  const p = parts.filter(Boolean)
  if (p.length <= 1) return p[0] ?? ''
  return `${p.slice(0, -1).join(', ')} and ${p[p.length - 1]}`
}

export interface CountClause {
  n: number | null | undefined
  /** The clause for this count, e.g. (n) => `${n} spoke for it`. */
  text: (n: number) => string
}

/** The clauses whose count is above 0, larger counts first when `leadLarger` (stable for ties), joined. */
export function countClauses(items: CountClause[], opts: { leadLarger?: boolean } = {}): string {
  const kept = items
    .map((c, i) => ({ n: typeof c.n === 'number' && Number.isFinite(c.n) ? c.n : 0, text: c.text, i }))
    .filter((c) => c.n > 0)
  if (opts.leadLarger) kept.sort((a, b) => b.n - a.n || a.i - b.i)
  return joinClauses(kept.map((c) => c.text(c.n)))
}

/** Hand-counted speakers on a topic: sides for and against, plus the speakers who only asked a question or took no side. */
export interface HandCountSpeakers {
  for?: number | null
  against?: number | null
  question?: number | null
  neutral?: number | null
}

const nonNeg = (v: number | null | undefined): number => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : 0)
const fmtN = (n: number) => n.toLocaleString('en-US')

/**
 * "29 speakers counted by hand in 4 states: 18 against and 3 for." (#1134, #1165): the one formatter for hand counts, used by
 * the caption basis and the hero points. `where` is the scope phrase with its leading space ("", " in 4 states", " in
 * Texas"): hand counts always name their scope. Larger side first, a zero side is left out, questions and no-side speakers
 * count in the total only. Null with no speakers at all, so nothing is stated for none (No Fabricated Data).
 */
export function handCountSentence(speakers: HandCountSpeakers | null | undefined, where: string): string | null {
  const total = nonNeg(speakers?.for) + nonNeg(speakers?.against) + nonNeg(speakers?.question) + nonNeg(speakers?.neutral)
  if (total < 1) return null
  const sides = countClauses(
    [
      { n: nonNeg(speakers?.against), text: (n) => `${fmtN(n)} against` },
      { n: nonNeg(speakers?.for), text: (n) => `${fmtN(n)} for` },
    ],
    { leadLarger: true },
  )
  return `${fmtN(total)} ${total === 1 ? 'speaker' : 'speakers'} counted by hand${where}${sides ? `: ${sides}` : ''}.`
}
