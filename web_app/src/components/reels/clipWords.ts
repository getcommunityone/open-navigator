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

/**
 * The caption lines that start in the clip, as one text; null when there are none. Captions mishear and are cut anywhere, so
 * the filter can miss a name. A line that may still identify someone is left out with the lines beside it, because a name can
 * start in one caption and end in the next.
 */
export function saidInClip(cues: readonly Cue[], start: number, end: number): Said | null {
  const lines = captionWords(cues.filter((c) => c.start >= start && c.start < end)).filter(Boolean)
  const risky = lines.map((line, i) => mayIdentify([line, lines[i + 1] ?? ''].join(' ')))
  const held = lines.map((_, i) => risky[i] || Boolean(risky[i - 1]))
  if (!lines.some((line, i) => !held[i] && /[a-z]/i.test(line))) return null
  const shown = lines.flatMap((line, i) => (held[i] ? (held[i - 1] ? [] : ['…']) : [line]))
  return { text: readableCase(shown.join(' ')), leftOut: held.includes(true) }
}
