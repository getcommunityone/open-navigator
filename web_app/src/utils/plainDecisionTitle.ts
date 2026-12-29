// A decision's title in plainer words (#5093): fixed rules over the record's own title, so nothing is added to it.

const VERB = '(?:approve|authorize|adopt|accept|ratify|hold|defer|table|postpone|deny|reject|substitute)'
/** The official verb a title opens with. The outcome chip says what happened, and the verb can contradict it ("Approve…", held). */
const LEAD = new RegExp(`^(?:${VERB}(?:\\s+and\\s+(?:conditionally\\s+)?${VERB})*|(?:approval|authorization|adoption) of)\\s+(?:(?:the|an?)\\s+)?`, 'i')
const FORM_THEN_SUBJECT = /^(?:substitute\s+)?(?:ordinance|resolution|legislation)\s+(?:on|for|regarding|concerning)\s+/i
/** Titles that read whole once the closing "ordinance" goes; any other keeps it ("Noise ordinance"). */
const WHOLE_WITHOUT_FORM =
  /\b(increase|decrease|change|adjustment|amendment|extension|agreement|contract|review|rewrite|annexation|rezoning|program|transfer|purchase|sale|moratorium|governance)s?\s+(?:ordinance|resolution|legislation)$/i

const letters = (w: string) => w.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '')

const CAPITALIZED = /^[A-Z][a-z]+(?:-[A-Za-z]+)*$/

/**
 * Lower-cases a word only when the record's own sentence uses it in lower case, and never inside a run of names. When the
 * sentence can't tell whether the word after a lowered one is a name ("Skate Park Repairs Underway"), the title stays as
 * recorded: half of each reads worse than either.
 */
function sentenceCase(title: string, statement: string): string {
  const stem = (w: string) => w.toLowerCase().slice(0, 6)
  const ordinary = new Set((statement.match(/\b[a-z][a-z-]*/g) ?? []).map(stem))
  // A capital in the middle of a sentence is a name; the one a sentence opens with isn't.
  const names = new Set([...statement.matchAll(/[a-z,;]\s+([A-Z][A-Za-z-]*)/g)].map((m) => stem(m[1]!)))
  let afterName = false
  let lowered = false
  const out: string[] = []
  for (const [i, word] of title.split(/\s+/).entries()) {
    const w = letters(word)
    if (!CAPITALIZED.test(w)) {
      afterName = /[A-Z]/.test(w) // an acronym or "DeKalb" starts a name; a lower-case word ends one
      lowered = false
      out.push(word)
      continue
    }
    const isOrdinary = ordinary.has(stem(w))
    if (i > 0 && !afterName && isOrdinary) {
      lowered = true
      out.push(word.toLowerCase())
      continue
    }
    if (lowered && !isOrdinary && !names.has(stem(w))) return title
    afterName = i > 0 || !isOrdinary
    out.push(word)
  }
  return out.join(' ')
}

export function plainDecisionTitle(headline: string, statement?: string | null): string {
  const original = headline.trim()
  let t = original.replace(LEAD, '').replace(FORM_THEN_SUBJECT, '')
  t = t.replace(/\b(ordinance|resolution)\s+substitute$/i, '$1').replace(/^substitute\s+(?=ordinance|resolution)/i, '')
  if (WHOLE_WITHOUT_FORM.test(t)) t = t.replace(/\s+\S+$/, '')
  if (t.split(/\s+/).filter(Boolean).length < 2) t = original
  if (statement) t = sentenceCase(t, statement)
  return t.charAt(0).toUpperCase() + t.slice(1)
}
