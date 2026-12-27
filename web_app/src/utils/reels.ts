// What a reel is, kept pure so it is tested: which meeting moments can be one, where its clip starts and ends, and what a
// swipe means. A clip starts at the second the topic comes up and ends where a recorded speaker turn ends. Without both,
// there is no reel: nothing is estimated.
import type { TopicMeeting } from '../api/topics'

export const MIN_CLIP_SECONDS = 15
export const MAX_CLIP_SECONDS = 60

/** One speaker turn of `GET /api/meetings/{id}/turns`. `text` is null when the privacy filter held it back. */
export interface Turn {
  start_seconds: number
  end_seconds?: number | null
  text?: string | null
}

/**
 * The clip for the moment at `start`: the turn that holds it, plus following whole turns while the clip stays within a
 * minute. A longer stretch is cut at a minute. Null when the turn has no end, its words were held back (someone is being
 * protected), or the clip can't reach 15 seconds.
 */
export function clipWindow(turns: readonly Turn[], start: number): { start: number; end: number } | null {
  const from = Math.floor(start)
  const i = turns.findIndex((t) => t.start_seconds <= from && t.end_seconds != null && t.end_seconds > from)
  if (i < 0 || !turns[i].text) return null
  let end = turns[i].end_seconds!
  for (let j = i + 1; j < turns.length && end - from < MAX_CLIP_SECONDS; j++) {
    const next = turns[j]
    if (!next.text || next.end_seconds == null) break
    if (next.end_seconds - from > MAX_CLIP_SECONDS && end - from >= MIN_CLIP_SECONDS) break
    end = next.end_seconds
  }
  end = Math.min(end, from + MAX_CLIP_SECONDS)
  return end - from >= MIN_CLIP_SECONDS ? { start: from, end } : null
}

export interface ReelCandidate {
  id: string
  topicSlug: string
  topicName: string
  videoId: string
  meetingId: number
  start: number
  meetingUrl: string
  title: string
  headline: string | null
  place: string
  date: string | null
  excerpt: string
}

export interface Reel extends ReelCandidate {
  end: number
}

const YT_ID = /^[A-Za-z0-9_-]{11}$/
/** A school's meeting may show a student on video (AGENTS.md, minors): none becomes a reel. */
const SCHOOL = /school|board of education|\bisd\b|unified|academy|student/i

/** A followed topic's meeting as a possible reel: a YouTube recording, a moment, a matched passage and a meeting page. */
export function reelCandidate(m: TopicMeeting, topicSlug: string, topicName: string): ReelCandidate | null {
  const meeting = /^\/meetings\/(\d+)/.exec(m.meeting_url ?? '')
  // An Open Publica transcript is timed against its own copy, so only our own YouTube recordings are clipped.
  if (!meeting || !m.excerpt || m.start_seconds == null || !YT_ID.test(m.video_id)) return null
  if (SCHOOL.test(`${m.jurisdiction_name ?? ''} ${m.title ?? ''}`)) return null
  const city = (m.city || m.jurisdiction_name || '').replace(/\s+(city|town|village|borough|township|municipality|cdp)$/, '')
  return {
    id: `${m.video_id}@${Math.floor(m.start_seconds)}`,
    topicSlug,
    topicName,
    videoId: m.video_id,
    meetingId: Number(meeting[1]),
    start: m.start_seconds,
    meetingUrl: `/meetings/${meeting[1]}?t=${Math.floor(m.start_seconds)}`,
    title: m.title || 'Meeting recording',
    headline: m.headline_title?.trim() || null,
    place: [city, m.state_code].filter(Boolean).join(', '),
    date: m.date,
    excerpt: m.excerpt,
  }
}

/** One topic after another, so no topic fills the top; a meeting is taken once. */
export function interleave(lists: readonly (readonly ReelCandidate[])[]): ReelCandidate[] {
  const out: ReelCandidate[] = []
  const seen = new Set<string>()
  const longest = Math.max(0, ...lists.map((l) => l.length))
  for (let i = 0; i < longest; i++) {
    for (const list of lists) {
      const c = list[i]
      if (c && !seen.has(c.videoId)) {
        seen.add(c.videoId)
        out.push(c)
      }
    }
  }
  return out
}

export type Swipe = 'follow' | 'skip' | 'next' | 'previous' | null

/** Right follows, left skips, up is the next reel, down the one before. A short drag does nothing. */
export function swipeAction(dx: number, dy: number, threshold = 80): Swipe {
  if (Math.max(Math.abs(dx), Math.abs(dy)) < threshold) return null
  if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? 'follow' : 'skip'
  return dy < 0 ? 'next' : 'previous'
}
