// Helpers for a topic's moments on a town page (#4632).
import { safeUrl } from '../api/homelessResources'
import type { TopicPlaceMeeting, TopicPlaceMeetings } from '../api/topics'
import { meetingPageHref } from '../lib/meetingHref'
import { clockLabel } from './trendingTerms'

export interface TopicRef {
  topicId: string
  slug: string
  /** Plain, neutral name for the heading: "Animal shelter". */
  label: string
  /** Two of the topic's words, for the ⓘ; left out when we don't hold them here. */
  words?: string
}

/** The animal shelters topic (curated_topics 100017) and its story's slug. */
export const ANIMAL_SHELTERS: TopicRef = {
  topicId: '100017',
  slug: 'animal-shelters',
  label: 'Animal shelter',
  words: '"animal shelter" or "animal control"',
}

/** Plain label for a meeting document link (#4636). */
export function documentLabel(documentType: string | null | undefined): string {
  if (documentType === 'minutes') return 'Open the minutes'
  if (documentType === 'agenda') return 'Open the agenda'
  return 'Open the document'
}

/** The link for one moment: our meeting page at the quoted second for a recording, or the document's own http(s) link (#4636). */
export function momentLink(m: TopicPlaceMeeting): { href: string | undefined; label: string; external?: boolean } {
  if (m.kind === 'document') {
    return { href: safeUrl(m.url) ?? undefined, label: documentLabel(m.document_type), external: true }
  }
  const seconds = m.start_seconds != null && m.start_seconds > 0 ? m.start_seconds : null
  const href = meetingPageHref({ url: m.url, youtubeId: m.youtube_id, videoId: m.meeting_id, startSeconds: seconds })
  return { href, label: seconds != null ? `Watch at ${clockLabel(seconds)}` : 'Open the meeting' }
}

/** Only this place's rows: the scope label names this place, so another government's meeting is never shown under it. */
export function ownRows(data: TopicPlaceMeetings | undefined, jurisdictionId: string): TopicPlaceMeeting[] {
  return (data?.items ?? []).filter((m) => !m.jurisdiction_id || m.jurisdiction_id === jurisdictionId)
}

function bodyDayKey(r: TopicPlaceMeeting): string {
  return `${r.jurisdiction_id ?? ''}|${r.meeting_date ?? ''}|${(r.meeting_title ?? '').trim().toLowerCase()}`
}

/** Drop an agenda when the same government, date, and body already has a minutes document, keeping order (#4636). */
export function dedupeTopicMoments(rows: TopicPlaceMeeting[]): TopicPlaceMeeting[] {
  const minutesKeys = new Set<string>()
  for (const r of rows) {
    if (r.kind === 'document' && r.document_type === 'minutes' && r.meeting_date) {
      minutesKeys.add(bodyDayKey(r))
    }
  }
  return rows.filter((r) => {
    if (r.kind === 'document' && r.document_type === 'agenda' && r.meeting_date) {
      return !minutesKeys.has(bodyDayKey(r))
    }
    return true
  })
}


/** Every live topic as a `TopicRef`, in the site's one topic order. Data centers is read by its name, the others by their id. */
export function liveTopicRefs(live: { id: string; title: string }[], stories: Record<string, { topicId: number }>): TopicRef[] {
  return live.flatMap((t) => {
    const topicId = t.id === 'data-centers' ? t.id : stories[t.id]?.topicId
    return topicId == null ? [] : [{ topicId: String(topicId), slug: t.id, label: t.title }]
  })
}
