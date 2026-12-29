// What one feed card says, built from the three real sources: the meeting list (`/api/meetings`), a followed topic's
// meetings (`/api/topics/{id}/meetings`) and the lenses (`/api/lenses`). A field the record lacks stays empty.
import type { MeetingCard } from '../../api/meetings'
import type { TopicMeeting } from '../../api/topics'
import { internalMeetingUrl, meetingPageHref } from '../../lib/meetingHref'
import { decisionIdFromUrl } from '../../lib/savedDecisions'
import { outcomeLabel } from '../../utils/decisionOutcome'
import type { Dated } from '../../utils/feed'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { meetingHref, NOT_ANALYZED, platformSourceNote } from '../../utils/whatsNewCard'
import type { ApiCard } from '../StoryLenses'

export interface FeedPost extends Dated {
  /** The government's name, with its state. */
  place: string
  /** The same, for the list of saved decisions, when the card itself leaves it out (a town's own page). */
  savedPlace?: string
  body: string | null
  headline: string
  /** An AI summary from the record, shown labelled. */
  summary: string | null
  /** A verbatim passage with `<mark>`ed words, and what it matched. */
  excerpt: string | null
  excerptLabel: string | null
  /** What was decided, in a sentence from the record's AI reading, always in sight under the picture (a town's own page). */
  sentence?: string | null
  /** "Approved 5–0": only from a recorded outcome or vote. */
  outcome: string | null
  /** Small status line ("Not read yet", where a platform's records are). */
  note: string | null
  videoId: string | null
  /** The second in the recording the card is about; null when none is recorded. */
  startSeconds: number | null
  meetingUrl: string | null
  decisionUrl: string | null
  /** The decision the card leads with (`event_decision_id`), which Save keeps; null when the card has none. */
  decisionId: string | null
  /** The place the card can follow (#5479): its id and its own name, both from the place table, never the card's
   *  wording. Null when the API vouches for no place. */
  placeId: string | null
  townName: string | null
  stateCode: string | null
}

const clean = (s?: string | null) => (s ?? '').trim()

const placeName = (name?: string | null, stateCode?: string | null) => {
  const n = clean(name).replace(/\s+(city|town|village|borough|township|municipality|cdp)$/, '')
  if (!stateCode || n.endsWith(`, ${stateCode}`)) return n || stateCode || ''
  return n ? `${n}, ${stateCode}` : stateCode
}

/** "Approved 5–0", "Approved", "5–0 vote", or nothing. */
export function outcomeChip(outcome?: string | null, yes?: number | null, no?: number | null): string | null {
  const word = outcomeLabel(outcome)
  const counted = yes != null && no != null && yes + no > 0 ? `${yes}–${no}` : null
  if (word && counted) return `${word} ${counted}`
  return word ?? (counted ? `${counted} vote` : null)
}

/** The second a recording link starts at (`?t=`), or null. */
function startOf(url?: string | null): number | null {
  if (!url) return null
  try {
    const t = Number.parseInt(new URL(url).searchParams.get('t') ?? '', 10)
    return t > 0 ? t : null
  } catch {
    return null
  }
}

export function meetingPost(m: MeetingCard): FeedPost {
  const platform = m.source === 'platform'
  const analyzed = m.analyzed !== false
  const lead = analyzed ? m.lead_decision : null
  const light = !analyzed && !platform ? clean(m.headline_title) && clean(m.headline_summary) : ''
  const startSeconds = startOf(m.jump_url)
  const url = meetingHref(m) ?? null
  const excerpt = !analyzed && !light ? clean(m.evidence) || null : null
  return {
    key: url ?? `meeting-${m.meeting_id ?? m.platform_meeting_id ?? m.video_id}`,
    date: m.date,
    place: placeName(m.city || m.jurisdiction, m.state_code),
    body: m.body_type_label || null,
    headline: clean(lead?.decision_headline) || (light ? clean(m.headline_title) : '') || clean(m.title) || m.record_label || 'Untitled meeting',
    summary: (analyzed ? clean(m.meeting_summary) || clean(m.headline_summary) : light ? clean(m.headline_summary) : '') || null,
    excerpt,
    excerptLabel: excerpt ? m.evidence_label || null : null,
    outcome: outcomeChip(lead?.outcome, lead?.yes, lead?.no),
    note: platform ? platformSourceNote(m) ?? m.record_label ?? null : !analyzed && !light ? NOT_ANALYZED : null,
    videoId: m.video_id,
    startSeconds,
    meetingUrl: url && startSeconds && url.startsWith('/') && !url.includes('?') ? `${url}?t=${startSeconds}` : url,
    decisionUrl: lead?.event_decision_id ? `/decisions/${encodeURIComponent(lead.event_decision_id)}` : null,
    decisionId: lead?.event_decision_id || null,
    // Only the record's own id is followed, under the place's own name: a town is never matched by its name.
    placeId: (m.jurisdiction_place_name && m.jurisdiction_id) || null,
    townName: (m.jurisdiction_id && placeName(m.jurisdiction_place_name, null)) || null,
    stateCode: m.state_code || null,
  }
}

/**
 * The same meeting on its own town's page (#5542): the town isn't named again, the public body's own name is, and what was
 * decided is in sight. The title loses its official verb, as on the rest of that page: "Approve…" can sit on a held item.
 */
export function townPost(m: MeetingCard): FeedPost {
  const post = meetingPost(m)
  const lead = m.analyzed === false ? null : m.lead_decision
  const headline = lead ? plainDecisionTitle(lead.decision_headline, lead.decision_statement) : post.headline
  const name = clean(m.title)
  return {
    ...post,
    headline,
    place: '',
    savedPlace: post.place,
    body: name && !headline.toLowerCase().includes(name.toLowerCase()) ? name : post.body,
    sentence: clean(lead?.decision_statement) || null,
    summary: lead?.decision_statement ? null : post.summary,
    placeId: null,
    townName: null,
  }
}

/** A followed topic's meeting, or null without a passage to show why it is here (web_app/CLAUDE.md, match evidence). */
export function topicPost(m: TopicMeeting, topicName: string): FeedPost | null {
  if (!m.excerpt) return null
  const ref = { url: m.meeting_url, videoId: m.video_id, youtubeId: m.youtube_id }
  return {
    key: meetingPageHref(ref) ?? m.video_id,
    date: m.date,
    place: placeName(m.city || m.jurisdiction_name, m.state_code),
    body: null,
    headline: clean(m.headline_title) || clean(m.title) || 'Meeting recording',
    summary: clean(m.headline_summary) || null,
    excerpt: m.excerpt,
    excerptLabel: topicName,
    outcome: null,
    note: null,
    videoId: m.youtube_id || m.video_id,
    startSeconds: m.start_seconds ?? null,
    meetingUrl: meetingPageHref({ ...ref, startSeconds: m.start_seconds }) ?? null,
    decisionUrl: null,
    decisionId: null,
    placeId: null,
    townName: null,
    stateCode: null,
  }
}

/** A Disputed decisions or minutes-compared card from the lenses. */
export function lensPost(c: ApiCard, index: number): FeedPost {
  const url = c.url ?? null
  const internal = url ? (internalMeetingUrl(url) ?? url) : null
  return {
    key: url ?? `lens-${index}-${c.headline}`,
    date: c.date ?? null,
    place: placeName(c.jurisdiction, c.state_code),
    body: c.meeting_type ?? null,
    headline: c.headline,
    summary: null,
    excerpt: c.description ?? null,
    excerptLabel: c.description ? c.description_label ?? null : null,
    outcome: null,
    note: c.stats.map((s) => `${s.value} ${s.label}`).join(' · ') || null,
    videoId: c.video_id ?? null,
    startSeconds: startOf(url),
    meetingUrl: internal?.startsWith('/decisions/') ? null : internal,
    decisionUrl: internal?.startsWith('/decisions/') ? internal : null,
    decisionId: decisionIdFromUrl(internal),
    placeId: null,
    townName: null,
    stateCode: null,
  }
}
