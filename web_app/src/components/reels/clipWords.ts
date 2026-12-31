// The words said in a clip (#5591), from the recording's timed captions as the API serves them: names already shortened and
// home addresses already taken out.
import api from '../../lib/api'
import type { components } from '../../lib/api.types'
import { readableCase } from '../../lib/readableCase'
import type { Cue } from '../../lib/transcriptMatch'
import { captionWords, mayIdentify } from '../record/momentWords'

/** The key the meeting and decision pages use, so a recording's captions are fetched once. */
export function transcriptQuery(videoId: string) {
  return {
    queryKey: ['meeting-transcript', videoId],
    queryFn: async () => (await api.get<components['schemas']['MeetingTranscript']>(`/meeting/${videoId}/transcript`)).data,
    staleTime: 10 * 60_000,
    retry: 1,
  }
}

export interface Said {
  text: string
  /** Some lines are left out, each run of them shown as "…". */
  leftOut: boolean
}

const STREET = '(street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|circle|place|terrace|trail|highway|parkway)'
const SHORTENED = "[A-Z][a-z'’-]+ [A-Z]\\."
const FULL_NAME = "[A-Z][a-z'’-]+ [A-Z][a-z'’-]+"
/** Words that name a part in the meeting, not a person: "University Commercial Applicant is requesting" (#5837). */
const ROLE = '(Applicants?|Petitioners?|Owners?|Developers?|Staff|Commission|Council|Board|Department|Committee|Company)'
const AND = ',?( and)?( uh| um)? '
/** What stands on a street without being a person: "the Library on 10th Avenue", "Work on Example Road" (#5861). */
const THING = '(Bridge|Building|Center|Church|Construction|Crossing|Developments?|Hospital|Hotel|House|Houses|Improvements?|Library|Lights?|Lot|Lots|Market|Park|Parking|Paving|Plaza|Projects?|Property|Properties|Rentals?|Repairs?|School|Sidewalks?|Signs?|Site|Speeding|Station|Store|Tower|Traffic|Village|Work|And|But|Down|Is|It|Off|Or|Out|Over|So|That|There|This|Those|Up)'
const ON_A_STREET = `(\\d+(st|nd|rd|th)|[A-Z][a-z'’-]+) ${STREET.replace(/[a-z]+/g, (w) => `[${w[0].toUpperCase()}${w[0]}]${w.slice(1)}`)}\\b`

/**
 * What gives a resident away in a minute of a meeting where speakers are called up one after another. Below the first, each
 * was found in a real clip after the API's filter had read it. `before` and `after`: how many more captions it runs over.
 */
const GIVES_AWAY: readonly { says: (text: string) => boolean; before?: number; after?: number }[] = [
  { says: mayIdentify },
  // Asked who they are and where they live: the answer takes the captions that follow.
  { says: found(/\b(your|his|her|their) (full |first |last |home )?(names?|address)\b|\bnames?,? (and )?address|\bthat (you|he|she|they) resides?\b/i), after: 4 },
  // "Georgia 30101" ends a home address, whatever the captions made of its street.
  { says: found(/\b[A-Z][a-z]+[.,]? (\d{5}|\d{2},\d{3})\b/), before: 2 },
  // "2987, Example Street"
  { says: found(new RegExp(`\\b\\d{1,6}, ([\\w.'’]+,? ){1,3}${STREET}\\b`, 'i')) },
  // A person by the street they live on: "Jane on 10th Avenue" (#5861).
  { says: found(new RegExp(`\\b(?!${ROLE}\\b|${THING}\\b)[A-Z][a-z'’-]+( [A-Z]\\.)? (over )?(on|at|off|from) ${ON_A_STREET}`)) },
  // A surname spelled out letter by letter.
  { says: found(/\b([a-z][\s.,-]+){3}[a-z]\b/i) },
  // Someone's family, and what is said of it: who is ill, how old they are, where they live.
  { says: found(/\b(my|your|his|her|their) (\w+ )?(mom|mother|dad|father|parents|wife|husband|brother|sister|aunt|uncle|cousin|niece|nephew)\b/i) },
  // A full name beside a shortened one is likely another resident's. So is the name of someone asking for a permit.
  { says: found(new RegExp(`${SHORTENED}${AND}${FULL_NAME}|${FULL_NAME}${AND}${SHORTENED}`)) },
  { says: found(new RegExp(`[A-Z][a-z'’-]+ (?!${ROLE}\\b)[A-Z][a-z'’-]+[.,]? ([Tt]hey're|[Hh]e's|[Ss]he's|is|are) (petitioning|requesting|applying)\\b`)) },
]

function found(re: RegExp) {
  return (text: string) => re.test(text)
}

/** Planning words YouTube's automatic captions get wrong the same way again and again, put right (#5837). */
const MISHEARD: readonly [RegExp, string][] = [
  [/\b(m)ultif[ -]family\b/gi, '$1ultifamily'],
  [/\b(r)eszon(e[sd]?|ings?)\b/gi, '$1ezon$2'],
  [/\b(r)easonzoning\b/gi, '$1ezoning'],
]
const mended = (line: string): string => MISHEARD.reduce((text, [wrong, right]) => text.replace(wrong, right), line)

/** Which captions stay off the page. Each is read with the next one, because a name can start in one and end in the other. */
function heldBack(lines: readonly string[]): boolean[] {
  const held = lines.map(() => false)
  lines.forEach((line, i) => {
    const two = [line, lines[i + 1] ?? ''].join(' ')
    for (const { says, before = 0, after = 0 } of GIVES_AWAY) if (says(two)) held.fill(true, Math.max(0, i - before), i + 2 + after)
  })
  return held
}

/**
 * The caption lines that start in the clip, as one text; null when there are none. Captions mishear and are cut anywhere, so
 * the filter can miss a name. A line that may still identify someone is left out with the lines beside it. The half minute
 * before the clip is read too, and never shown: a speaker asked for their address there gives it in the clip.
 */
export function saidInClip(cues: readonly Cue[], start: number, end: number): Said | null {
  const linesFrom = (from: number, to: number) => captionWords(cues.filter((c) => c.start >= from && c.start < to)).filter(Boolean).map(mended)
  const before = linesFrom(start - 30, start)
  const lines = linesFrom(start, end)
  const held = heldBack([...before, ...lines, ...linesFrom(end, end + 10)]).slice(before.length)
  if (!lines.some((line, i) => !held[i] && /[a-z]/i.test(line))) return null
  const shown = lines.flatMap((line, i) => (held[i] ? (i > 0 && held[i - 1] ? [] : ['…']) : [line]))
  return { text: readableCase(shown.join(' ')), leftOut: lines.some((_, i) => held[i]) }
}

export interface CaptionWord {
  text: string
  start: number
  end: number
}
/** A few words shown together, from the first word's start until the next few. */
export interface CaptionPhrase {
  start: number
  end: number
  words: CaptionWord[]
}

const PHRASE_WORDS = 4
const PHRASE_LETTERS = 18
const LEFT_OUT = '…'
/** Words stay up through a pause this long, as a caption on the video would. */
const PAUSE_SECONDS = 3
/** The slowest a word is taken to be said: past it the speaker has stopped, and the caption was only left on screen. */
const SECONDS_A_WORD = 0.6

/**
 * The words of a clip a few at a time, each with the seconds it is said (#5749). Our transcripts time a caption, not its
 * words, so a caption's words share its time by their length. The lines `saidInClip` leaves out are left out here too,
 * with "…" up for as long as they are said (#5837).
 */
export function captionPhrases(cues: readonly Cue[], start: number, end: number): CaptionPhrase[] {
  const near = cues.filter((c) => c.start >= start - 30 && c.start < end + 10)
  const lines = captionWords(near)
    .map((text, i) => ({ text: mended(text).replace(/(\d+,? ?)?\(address removed\)/g, ` ${LEFT_OUT} `).trim().replace(/\s+/g, ' '), at: near[i].start }))
    .filter((l) => l.text)
  const held = heldBack(lines.map((l) => l.text))
  // Capitals are judged over the clip, as in Details: one short line has too few letters to tell.
  const cased = readableCase(lines.map((l) => l.text).join(' ')).split(' ')
  const phrases: CaptionPhrase[] = []
  let read = 0
  let run: CaptionWord[] = []
  const close = () => {
    if (run.length) phrases.push({ start: run[0].start, end: run[run.length - 1].end, words: run })
    run = []
  }
  lines.forEach((line, i) => {
    const count = line.text.split(' ').length
    const said = cased.slice(read, (read += count))
    const next = lines[i + 1]?.at ?? Infinity
    if (held[i] || line.at >= end) {
      close()
      const from = Math.max(line.at, start)
      const last = phrases[phrases.length - 1]
      if (line.at >= end || next <= from || next === Infinity) return
      if (last?.words[0].text === LEFT_OUT && last.words.length === 1) last.end = last.words[0].end = next
      else phrases.push({ start: from, end: next, words: [{ text: LEFT_OUT, start: from, end: next }] })
      return
    }
    const length = Math.min(Math.max(next - line.at, 0.2), count * SECONDS_A_WORD)
    const letters = said.reduce((sum, w) => sum + w.length + 2, 0)
    let at = line.at
    for (const text of said) {
      const word = { text, start: at, end: (at += (length * (text.length + 2)) / letters) }
      const last = run[run.length - 1]
      if (last && (run.length >= PHRASE_WORDS || run.map((w) => w.text).join(' ').length + 1 + text.length > PHRASE_LETTERS || /[.?!]$/.test(last.text) || word.start - last.end > 0.5)) close()
      if (word.end > start) run.push(word)
    }
  })
  close()
  // A phrase stays up until the next one, so the words don't blink off between two captions.
  return phrases.filter((p) => p.words.some((w) => /[a-z0-9…]/i.test(w.text))).map((p, i, all) => ({ ...p, end: all[i + 1] && all[i + 1].start - p.end < PAUSE_SECONDS ? all[i + 1].start : p.end + 0.4 }))
}

/** What is said at a second: the phrase, and which of its words is lit. Null when nobody is speaking. */
export function phraseAt(phrases: readonly CaptionPhrase[], second: number): { phrase: CaptionPhrase; word: number } | null {
  const phrase = phrases.find((p) => second >= p.start && second < p.end)
  if (!phrase) return null
  return { phrase, word: phrase.words.reduce((lit, w, i) => (second >= w.start ? i : lit), 0) }
}
