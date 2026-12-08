/**
 * All-capitals text in sentence case (#2589). Some meetings' captions and source excerpts arrive in capitals, which
 * reads as shouting. Display only: what we store and serve is unchanged. Mixed-case text is returned as it is.
 */

// Acronyms that aren't English words, kept in capitals. Words such as US, IT or AM are left out on purpose.
const ACRONYMS = new Set([
  'USA', 'LLC', 'HOA', 'EPA', 'FBI', 'CEO', 'PDF', 'TV', 'AI', 'ADA', 'FEMA', 'HUD', 'NAACP', 'ICE', 'DMV', 'IRS',
  'FAA', 'FCC', 'GIS', 'HVAC', 'LED', 'MPH', 'NASA', 'NFL', 'NBA', 'SNAP', 'WIC', 'YMCA', 'COVID', 'ALPR', 'ATF', 'CDC',
])

const MIN_LETTERS = 8

/** True when the text is all capitals: at least 8 letters and at most 2% lower case. */
export function isAllCaps(text: string): boolean {
  const letters = text.replace(/<\/?mark>/g, '').replace(/[^A-Za-z]/g, '')
  if (letters.length < MIN_LETTERS) return false
  const lower = letters.replace(/[^a-z]/g, '').length
  return lower / letters.length <= 0.02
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
      return part.replace(/[A-Za-z][A-Za-z']*|[.!?]+/g, (tok) => {
        if (/^[.!?]+$/.test(tok)) {
          startOfSentence = true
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
