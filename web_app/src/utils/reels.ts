// What a reel is, kept pure so it is tested: a clip of a decision as `GET /api/reels` serves it, and what a swipe means.
// Nothing is estimated: a value the record lacks stays null.
import type { ReelClip } from '../api/reels'

export const MIN_CLIP_SECONDS = 15
export const MAX_CLIP_SECONDS = 60

export interface Reel {
  /** The decision's id. */
  id: string
  videoId: string
  start: number
  end: number
  headline: string
  outcome: string | null
  voteYes: number | null
  voteNo: number | null
  jurisdictionId: string | null
  stateCode: string | null
  townName: string | null
  /** "Town, ST"; empty when the record has neither. */
  place: string
  bodyName: string | null
  date: string | null
  meetingUrl: string
  decisionUrl: string
}

const YT_ID = /^[A-Za-z0-9_-]{11}$/

/** A served clip as a reel. Null when it can't be played: the API already holds both rules, this is a second check. */
export function reelFromClip(clip: ReelClip): Reel | null {
  const start = Math.floor(clip.start_seconds)
  const end = Math.floor(clip.end_seconds)
  if (end - start < MIN_CLIP_SECONDS || !YT_ID.test(clip.video_id)) return null
  const townName = clip.jurisdiction_name?.replace(/\s+(city|town|village|borough|township|municipality|cdp)$/, '') || null
  return {
    id: clip.event_decision_id,
    videoId: clip.video_id,
    start,
    end,
    headline: clip.headline,
    outcome: clip.outcome ?? null,
    voteYes: clip.vote_yes ?? null,
    voteNo: clip.vote_no ?? null,
    jurisdictionId: clip.jurisdiction_id ?? null,
    stateCode: clip.state_code ?? null,
    townName,
    place: [townName, clip.state_code].filter(Boolean).join(', '),
    bodyName: clip.body_name ?? null,
    date: clip.meeting_date ?? null,
    meetingUrl: `/meetings/${clip.event_meeting_id}?t=${start}`,
    decisionUrl: `/decisions/${encodeURIComponent(clip.event_decision_id)}`,
  }
}

/** "4–1", only when the record has both counts. */
export function voteTally(yes: number | null, no: number | null): string | null {
  return typeof yes === 'number' && typeof no === 'number' ? `${yes}–${no}` : null
}

/** One list after another, so no followed town or topic fills the top; a clip is taken once. */
export function interleave(lists: readonly (readonly Reel[])[]): Reel[] {
  const out: Reel[] = []
  const seen = new Set<string>()
  const longest = Math.max(0, ...lists.map((l) => l.length))
  for (let i = 0; i < longest; i++) {
    for (const list of lists) {
      const r = list[i]
      if (r && !seen.has(r.id)) {
        seen.add(r.id)
        out.push(r)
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
