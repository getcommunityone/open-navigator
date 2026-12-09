/**
 * All-capitals text in sentence case (#2589). Some meetings' captions and source excerpts arrive in capitals, which
 * reads as shouting. Display only: what we store and serve is unchanged. Mixed-case text is returned as it is.
 * #2913: captions often carry a speaker label in mixed case inside the capitals (">> Sarah Baxter: THANK YOU."), so
 * detection counts the letters in all-caps words, and casing leaves mixed-case words (labels, names) as they are.
 */

// Acronyms that aren't English words, kept in capitals. Words such as US, IT or AM are left out on purpose.
const ACRONYMS = new Set([
  'USA', 'LLC', 'HOA', 'EPA', 'FBI', 'CEO', 'PDF', 'TV', 'AI', 'ADA', 'FEMA', 'HUD', 'NAACP', 'ICE', 'DMV', 'IRS',
  'FAA', 'FCC', 'GIS', 'HVAC', 'LED', 'MPH', 'NASA', 'NFL', 'NBA', 'SNAP', 'WIC', 'YMCA', 'COVID', 'ALPR', 'ATF', 'CDC',
])

const MIN_LETTERS = 8
const CAPS_SHARE = 0.8
// A caption's speaker label: up to four mixed-case words before a colon, after an optional ">>" (">> Sarah Baxter:").
const SPEAKER_LABEL = /(?:>>\s*)?(?:[A-Z][a-z][\w.'-]*\s?){1,4}:/g

/**
 * True when the text is shouting: speaker labels set aside, at least 8 letters sit in all-caps words and they are at
 * least 80% of all letters. A one-letter word (I, A) counts as caps; a mixed-case name in the text doesn't stop it.
 */
export function isAllCaps(text: string): boolean {
  const words = text.replace(/<\/?mark>/g, '').replace(SPEAKER_LABEL, ' ').match(/[A-Za-z]+/g) ?? []
  let all = 0
  let caps = 0
  for (const w of words) {
    all += w.length
    if (w === w.toUpperCase()) caps += w.length
  }
  if (caps < MIN_LETTERS) return false
  return caps / all >= CAPS_SHARE
}

export function readableCase(text: string): string
export function readableCase(text: string | null | undefined): string | null | undefined
export function readableCase(text: string | null | undefined): string | null | undefined {
  if (!text || !isAllCaps(text)) return text
  // Split off <mark> tags so they stay as they are; case the text between them.
  const parts = text.split(/(<\/?mark>)/)
  let startOfSentence = true
  return parts
    .map((part) => {
      if (part === '<mark>' || part === '</mark>') return part
      return part.replace(/[A-Za-z][A-Za-z']*|[.!?:]+|>>/g, (tok) => {
        if (/^([.!?:]+|>>)$/.test(tok)) {
          startOfSentence = true
          return tok
        }
        // A word already in mixed case (a speaker label, a name) stays as written.
        if (/[a-z]/.test(tok) && /[A-Z]/.test(tok)) {
          startOfSentence = false
          return tok
        }
        const word = tok.toUpperCase()
        let out: string
        if (ACRONYMS.has(word.replace(/'S$/, ''))) out = word.replace(/'S$/, "'s")
        else if (/^I('(M|VE|LL|D))?$/.test(word)) out = `I${word.slice(1).toLowerCase()}`
        else out = tok.toLowerCase()
        if (startOfSentence) {
          out = out.charAt(0).toUpperCase() + out.slice(1)
          startOfSentence = false
        }
        return out
      })
    })
    .join('')
}
