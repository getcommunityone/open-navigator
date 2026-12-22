import type { TopicStates } from '../api/topics'
import type { StateQuote } from '../components/home/StoryStatesMap'
import { stanceFromPublicLean } from './mapQuote'
import { quoteStanceNote } from './topicPositions'

/**
 * Each state's passages to quote on the national map (#1357), by state code, from `GET /api/topics/{id}/states` (`newest`).
 * Verbatim excerpts of real meetings; the stance note says only what the record's own public reading says (#1230).
 * Shared by the topic stories and the Data Center Story (#2042), so one topic's map quotes the same way on both.
 */
export function topicStateQuotes(newest: TopicStates['newest'] | null | undefined, slug: string, topicWord: string): Map<string, StateQuote[]> {
  const out = new Map<string, StateQuote[]>()
  for (const m of newest ?? []) {
    if (!m.state_code || !m.excerpt) continue
    const list = out.get(m.state_code) ?? []
    if (!out.has(m.state_code)) out.set(m.state_code, list)
    list.push({
      place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '),
      band: stanceFromPublicLean(m.public_stance),
      text: m.excerpt,
      date: m.date ?? null,
      meeting: m.title ?? null,
      // Where the public stood at the quoted meeting (#1230): the API picks a meeting where it took a side first.
      stanceNote: quoteStanceNote(slug, topicWord, m.public_stance),
      url: m.video_url ?? null,
      // An Open Publica transcript has no YouTube id of its own; its recording's id plays at the quote while `url` stays
      // the openpublica.com citation (#2725).
      videoId: m.youtube_id ?? m.video_id ?? null,
      // Direct archive.org media fallback when there is no YouTube recording (#3064).
      audioUrl: m.audio_url ?? null,
      // A still for a recording not on YouTube (#3500); only the API's real value, never a stand-in.
      thumbnailUrl: m.thumbnail_url ?? null,
      // Where the topic first comes up in the recording (#2547), from timed captions; null without timings.
      startSeconds: m.start_seconds ?? null,
      // Named only where the speaker introduced themselves on the record (#1231).
      speakerName: m.speaker_display_name ?? null,
      role: m.speaker_role ?? null,
    })
  }
  return out
}
