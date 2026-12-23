// A decision's title in plainer words (#5093): fixed rules over the record's own title, so nothing is added to it.

const VERB = '(?:approve|authorize|adopt|accept|ratify|hold|defer|table|postpone|deny|reject|substitute)'
/** The official verb a title opens with. The outcome chip says what happened, and the verb can contradict it ("Approve…", held). */
const LEAD = new RegExp(`^(?:${VERB}(?:\\s+and\\s+(?:conditionally\\s+)?${VERB})*|(?:approval|authorization|adoption) of)\\s+(?:(?:the|an?)\\s+)?`, 'i')
const FORM_THEN_SUBJECT = /^(?:substitute\s+)?(?:ordinance|resolution|legislation)\s+(?:on|for|regarding|concerning)\s+/i
/** Titles that read whole once the closing "ordinance" goes; any other keeps it ("Noise ordinance"). */
const WHOLE_WITHOUT_FORM =
  /\b(increase|decrease|change|adjustment|amendment|extension|agreement|contract|review|rewrite|annexation|rezoning|program|transfer|purchase|sale|moratorium|governance)s?\s+(?:ordinance|resolution|legislation)$/i

const letters = (w: string) => w.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, '')

/** Lower-cases a word only when the record's own sentence uses it in lower case, and never inside a run of names. */
function sentenceCase(title: string, statement: string): string {
  const lower = (statement.match(/\b[a-z][a-z-]*/g) ?? []).map((w) => w.slice(0, 6))
  const ordinary = new Set(lower)
  let afterName = false
  return title
    .split(/\s+/)
    .map((word, i) => {
      const w = letters(word)
      if (!/^[A-Z][a-z]+(?:-[A-Za-z]+)*$/.test(w)) {
        afterName = /[A-Z]/.test(w) // an acronym or "DeKalb" starts a name; a lower-case word ends one
        return word
      }
      const isOrdinary = ordinary.has(w.toLowerCase().slice(0, 6))
      if (i === 0) {
        afterName = !isOrdinary
        return word
      }
      if (afterName || !isOrdinary) {
        afterName = true
        return word
      }
      return word.toLowerCase()
    })
    .join(' ')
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
