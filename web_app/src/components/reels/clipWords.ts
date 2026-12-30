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
const AND = ',?( and)?( uh| um)? '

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
  // A surname spelled out letter by letter.
  { says: found(/\b([a-z][\s.,-]+){3}[a-z]\b/i) },
  // Someone's family, and what is said of it: who is ill, how old they are, where they live.
  { says: found(/\b(my|your|his|her|their) (\w+ )?(mom|mother|dad|father|parents|wife|husband|brother|sister|aunt|uncle|cousin|niece|nephew)\b/i) },
  // A full name beside a shortened one is likely another resident's. So is the name of someone asking for a permit.
  { says: found(new RegExp(`${SHORTENED}${AND}${FULL_NAME}|${FULL_NAME}${AND}${SHORTENED}`)) },
  { says: found(new RegExp(`${FULL_NAME}[.,]? ([Tt]hey're|[Hh]e's|[Ss]he's|is|are) (petitioning|requesting|applying)\\b`)) },
]

function found(re: RegExp) {
  return (text: string) => re.test(text)
}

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
  const linesFrom = (from: number, to: number) => captionWords(cues.filter((c) => c.start >= from && c.start < to)).filter(Boolean)
  const before = linesFrom(start - 30, start)
  const lines = linesFrom(start, end)
  const held = heldBack([...before, ...lines, ...linesFrom(end, end + 10)]).slice(before.length)
  if (!lines.some((line, i) => !held[i] && /[a-z]/i.test(line))) return null
  const shown = lines.flatMap((line, i) => (held[i] ? (i > 0 && held[i - 1] ? [] : ['…']) : [line]))
  return { text: readableCase(shown.join(' ')), leftOut: lines.some((_, i) => held[i]) }
}
