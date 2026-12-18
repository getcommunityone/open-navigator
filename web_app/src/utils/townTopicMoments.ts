// Helpers for a topic's moments on a town page (#4632).
import type { TopicPlaceMeeting, TopicPlaceMeetings } from '../api/topics'
import { meetingPageHref } from '../lib/meetingHref'
import { clockLabel } from './trendingTerms'

export interface TopicRef {
  topicId: string
  slug: string
  /** Plain, neutral name for the heading: "Animal shelter". */
  label: string
  /** Two of the topic's words, for the ⓘ. */
  words: string
}

/** The animal shelters topic (curated_topics 100017) and its story's slug. */
export const ANIMAL_SHELTERS: TopicRef = {
  topicId: '100017',
  slug: 'animal-shelters',
  label: 'Animal shelter',
  words: '"animal shelter" or "animal control"',
}

/** The link for one moment: our meeting page at the quoted second when we know it, else the meeting. */
export function momentLink(m: TopicPlaceMeeting): { href: string | undefined; label: string } {
  const seconds = m.start_seconds != null && m.start_seconds > 0 ? m.start_seconds : null
  const href = meetingPageHref({ url: m.url, youtubeId: m.youtube_id, videoId: m.meeting_id, startSeconds: seconds })
  return { href, label: seconds != null ? `Watch at ${clockLabel(seconds)}` : 'Open the meeting' }
}

/** Only this place's rows: the scope label names this place, so another government's meeting is never shown under it. */
export function ownRows(data: TopicPlaceMeetings | undefined, jurisdictionId: string): TopicPlaceMeeting[] {
  return (data?.items ?? []).filter((m) => !m.jurisdiction_id || m.jurisdiction_id === jurisdictionId)
}

