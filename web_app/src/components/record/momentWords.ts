// The words spoken when a meeting takes a decision up (#5569), from the recording's timed transcript.
import type { Cue } from '../../lib/transcriptMatch'
import { HIDDEN_ADDRESS } from '../../utils/hiddenAddress'

const MAX_WORDS = 45

/**
 * Words that keep a quote off the top of the page. The transcript is already served with names shortened and addresses
 * removed, but a machine transcript can break up what the filter looks for, so a quote is held back when it may hold a
 * private person's own words about themselves, an address, a half-shortened name, or anything about a child or a student.
 */
const HOLD_BACK: readonly RegExp[] = [
  HIDDEN_ADDRESS,
  /\b(my name is|my name's|i live|i reside|we live|we reside|my (home|house|address))\b/i,
  /\b(students?|pupils?|child(ren)?|kids?|youths?|juveniles?|minors|teen(ager)?s?|scouts?|boys?|girls?|daughters?|sons?|grand(sons?|daughters?|child(ren)?)|(high|middle|elementary|junior|grade) school)\b/i,
  /\b\d{1,6}\s+(?:[a-z0-9.]+\s+){0,3}(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|circle|place|pl|terrace|trail|highway|parkway)\b/i,
  /\b(property located|is the agent)\b/i,
  /\b[A-Z][a-z]+ [A-Z]\. [A-Z][a-z]+/,
  // A full name we can't place: someone called up or appointed ("Ms. Jane Doe"), or giving their own name after a greeting.
  // It may be an official, and then a quote is lost; it may also be a resident.
  /\b(Mr|Mrs|Ms|Miss)\.? [A-Z][a-z]+ [A-Z][a-z]+/,
  /\b[Gg]ood (morning|afternoon|evening)[.,]?( (everyone|everybody|all|council|commissioners|mayor|board)[.,]?)?( (I'm|I am|this is))? (?!(Council|Mayor|Madam|Mr|Mrs|Ms|Miss|Chair|Commission|Board|Members?)\b)[A-Z][a-z]+ [A-Z][a-z]+/,
]

/** Whether the words around a decision may be quoted at all. `about` is the decision's own headline and text. */
export function mayQuote(quote: string, about: string): boolean {
  return !HOLD_BACK.some((re) => re.test(quote)) && !HOLD_BACK.slice(0, 3).some((re) => re.test(about))
}

/** Whether a caption line may name a private person, say where they live or be about a child. The filter's own "(address removed)" does not. */
export function mayIdentify(line: string): boolean {
  return HOLD_BACK.slice(1).some((re) => re.test(line))
}

/**
 * What each caption adds, without sound marks. Some recordings have rolling captions: a line is sent again a hundredth of a
 * second later with the next one added, so read as they come the words seem to be said three times. There, a caption gives
 * only the words the one before it didn't end with. Other captions are left as they are: a word said twice stays twice.
 */
export function captionWords(cues: readonly Cue[]): string[] {
  const rolling = cues.some((c, i) => i > 0 && c.start - cues[i - 1].start <= 0.05 && c.text.startsWith(cues[i - 1].text))
  let before: string[] = []
  return cues.map((c) => {
    // ">>" marks a new speaker and "[clears throat]" a sound: neither is a word anyone said.
    const words = c.text.replace(/\[[^\]]*\]/g, ' ').replace(/(>|&gt;){2}/g, ' ').split(/\s+/).filter(Boolean)
    let again = rolling ? Math.min(before.length, words.length) : 0
    while (again > 0 && before.slice(-again).join(' ') !== words.slice(0, again).join(' ')) again--
    before = words
    return words.slice(again).join(' ')
  })
}

/** About 45 words from the moment on, cut where a caption ends; null when nothing was said there. */
export function spokenAt(cues: readonly Cue[], seconds: number): string | null {
  const from = cues.findIndex((c) => c.start >= seconds - 2)
  if (from < 0 || cues[from].start > seconds + 15) return null
  const said: string[] = []
  let words = 0
  for (const text of captionWords(cues.slice(from).filter((c) => c.start <= seconds + 45))) {
    if (words >= MAX_WORDS) break
    if (!text) continue
    said.push(text)
    words += text.split(' ').length
  }
  const all = said.join(' ')
  // Fewer than eight words is a "thank you" or a "second", not the item.
  return words >= 8 ? all : null
}
