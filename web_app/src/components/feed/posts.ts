// What one feed card says, built from the three real sources: the meeting list (`/api/meetings`), a followed topic's
// meetings (`/api/topics/{id}/meetings`) and the lenses (`/api/lenses`). A field the record lacks stays empty.
import type { MeetingCard } from '../../api/meetings'
import type { TopicMeeting } from '../../api/topics'
import { internalMeetingUrl, meetingPageHref } from '../../lib/meetingHref'
import { decisionIdFromUrl } from '../../lib/savedDecisions'
import { outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import type { Dated } from '../../utils/feed'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { townPath } from '../../utils/townPaths'
import { agendaLine, isGenericRecordTitle, meetingHref, NOT_ANALYZED, platformSourceNote } from '../../utils/whatsNewCard'
import type { ApiCard } from '../StoryLenses'

export interface FeedPost extends Dated {
  /** The government's name, with its state. */
  place: string
  /** The town's own page, when the record names its id. */
  placeUrl: string | null
  /** The same place, for the list of saved decisions, when the card itself leaves it out (a town's own page). */
  savedPlace?: string
  body: string | null
  /** The topic of the short list the decision belongs to (#5566), as the API gives it. */
  topic: string | null
  headline: string
  /** What was decided, or what the meeting was about, in the record's AI reading. Always in sight, with its label. */
  sentence: string | null
  /** A verbatim passage with `<mark>`ed words, and what it matched. */
  excerpt: string | null
  excerptLabel: string | null
  /** The result on record in a word or a few ("Approved"), and its count ("5–0 vote"). */
  outcome: string | null
  vote: string | null
  /** Why the card is in the reader's own feed ("Because you follow Testville"). */
  why?: string | null
  /** Small status line ("Not read yet", where a platform's records are). */
  note: string | null
  videoId: string | null
  /** The second in the recording the card is about; null when none is recorded. */
  startSeconds: number | null
  meetingUrl: string | null
  /** We hold only the government's agenda or minutes: no video and no page of ours (#5777). */
  recordsOnly?: boolean
  decisionUrl: string | null
  /** The decision the card leads with (`event_decision_id`), which Save keeps; null when the card has none. */
  decisionId: string | null
  /** The subject as recorded, which picks a drawing for a card with no recording and no photo of its town. */
  subject: string | null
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

const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** The longest result a badge can hold. A longer one is a sentence, and the card already has that under the picture. */
const BADGE_MAX = 32
/** What the record says when it holds no result ("Not reached in transcript", "Not stated"): a gap of ours, not a result. */
const NO_RESULT = /\btranscript\b|\bnot (?:stated|specified|recorded|given|clear|available)\b|\bun(?:known|clear|specified)\b|^(?:n\/a|none)$/i

/** The record's result in its own words when it is too long for a badge; null when the record holds none. */
export function outcomeInFull(outcome?: string | null): string | null {
  const whole = outcomeLabel(outcome)
  return whole && !NO_RESULT.test(whole) ? capital(whole) : null
}

/**
 * The result as the badge says it: the record's own words, without what follows in brackets or after a semicolon. A result
 * too long for a badge is left to the sentence, never cut into different words.
 */
export function outcomeBadge(outcome?: string | null): string | null {
  const whole = outcomeLabel(outcome)
  if (!whole || NO_RESULT.test(whole)) return null
  const word = whole.length <= BADGE_MAX && !/[(;]/.test(whole) ? whole : whole.split(/\s*[(;]/)[0]!.trim()
  // "Approved in part; denied in part" is neither, so its first half alone would say something else.
  if (!word || word.length > BADGE_MAX || outcomeTone(word) !== outcomeTone(whole)) return null
  return capital(word)
}

/** "5–0 vote", from a recorded count of both sides. */
export function voteText(yes?: number | null, no?: number | null): string | null {
  return yes != null && no != null && yes + no > 0 ? `${yes}–${no} vote` : null
}

/**
 * How a hidden address reads when we can't say where it is. A sentence keeps it; a headline reads whole without it. An address
 * with an area ("a home in northeast Springfield near Main St") stays, because it says something.
 */
const NO_ADDRESS = '(?:a home |homes )?\\((?:address removed|address(?:es)? not shown)\\)|(?:an address|addresses) \\(not shown\\)'
const REMOVED = new RegExp(`\\s*\\b(?:at|on|for|of|near|from)\\s+(?:${NO_ADDRESS})|${NO_ADDRESS}`, 'gi')

/** A decision's headline as a plain sentence: no official verb, and no gap where a home address was. */
export function plainHeadline(headline: string, statement?: string | null): string {
  const text = headline.replace(REMOVED, ' ').replace(/\s+([,;:.])/g, '$1').replace(/^[\s,;:.–-]+/, '').replace(/\s+/g, ' ').trim()
  return plainDecisionTitle(text || headline, statement)
}

const MONTHS = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*'
const TITLE_DATE = new RegExp(`\\b(?:\\d{1,4}[./_-]\\d{1,2}[./_-]\\d{1,4}|${MONTHS}\\.? \\d{1,2}(?:st|nd|rd|th)?,? \\d{4}|\\d{1,2} ${MONTHS}\\.? \\d{4}|\\d{6,8})\\b`, 'gi')

/** A meeting's title without the recording's file name: "12.22.26 City Council Meeting.mp4" is "City Council Meeting". */
export function plainMeetingTitle(title?: string | null): string {
  const t = clean(title)
    .replace(/\.(?:mp4|mp3|m4a|mov|wmv|pdf)$/i, '')
    .replace(/_/g, ' ')
    .replace(TITLE_DATE, ' ')
    .replace(/\(\s*\)/g, ' ')
    .replace(/\s+/g, ' ')
    .replace(/^[\s,.:;|()—–-]+|[\s,.:;|(—–-]+$/g, '')
    // "Governing Body Meeting of" is what is left when the date goes.
    .replace(/(?:\s+(?:of|on|for|from|held|dated)(?: the)?)+$/i, '')
  return /[a-z]{3}/i.test(t) ? capital(t) : ''
}

const BODY = /\b(?:council|commission|board|committee|authority|court|trustees|supervisors|aldermen|selectmen|assembly|subcommittee)\b/i

/**
 * The public body, by its own name when the meeting's title is one ("Zoning Board of Adjustment"), else its kind. The town is
 * named beside it, so it isn't said twice.
 */
export function bodyName(m: Pick<MeetingCard, 'title' | 'body_type_label'>, place: string): string | null {
  const name = plainMeetingTitle(m.title)
    .replace(/(?:\s+[–-])?(?:\s+(?:regular|special|called|work|virtual))*\s+(?:meeting|session)$/i, '')
    .replace(/[\s,:;|(–-]+$/, '')
  if (!BODY.test(name) || /\d/.test(name) || name.length > 60) return m.body_type_label || null
  const town = place.replace(/, [A-Z]{2}$/, '').toLowerCase()
  const lead = [`city of ${town} `, `town of ${town} `, `${town} `].find((l) => name.toLowerCase().startsWith(l))
  const rest = lead ? name.slice(lead.length) : name
  return rest.split(' ').length > 1 && !/^county\b/i.test(rest) ? rest : name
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
  // The decision's own moment (#5566); a meeting we haven't read opens at the passage that matched.
  const startSeconds = lead?.start_seconds || startOf(m.jump_url)
  const url = meetingHref(m) ?? null
  const excerpt = !analyzed && !light ? clean(m.evidence) || null : null
  // The place table's own name first: it is the one the link opens, and a recording's channel can leave the town out.
  const place = placeName((m.jurisdiction_id && m.jurisdiction_place_name) || m.city || m.jurisdiction, m.state_code)
  const named = bodyName(m, place)
  const said = clean(lead?.decision_headline)
  const headline = said
    ? plainHeadline(said, lead?.decision_statement)
    : (light ? clean(m.headline_title) : '') || (platform && isGenericRecordTitle(m.title) ? '' : plainMeetingTitle(m.title)) || named || 'Public meeting'
  // A meeting with no decision can be headed by its board's name, which isn't said twice.
  const body = named === headline ? null : named
  const summary = analyzed ? clean(m.meeting_summary) || clean(m.headline_summary) : light ? clean(m.headline_summary) : ''
  return {
    key: url ?? `meeting-${m.meeting_id ?? m.platform_meeting_id ?? m.video_id}`,
    date: m.date,
    place,
    placeUrl: m.jurisdiction_id ? townPath(m.jurisdiction_id) : null,
    body,
    topic: lead?.topic_label || null,
    headline,
    sentence: clean(lead?.decision_statement) || summary || agendaLine(m) || null,
    excerpt,
    excerptLabel: excerpt ? m.evidence_label || null : null,
    outcome: outcomeBadge(lead?.outcome),
    vote: voteText(lead?.yes, lead?.no),
    note: platform ? platformSourceNote(m) ?? m.record_label ?? null : !analyzed && !light ? NOT_ANALYZED : null,
    videoId: m.video_id,
    recordsOnly: platform,
    startSeconds,
    meetingUrl: url && startSeconds && url.startsWith('/') && !url.includes('?') ? `${url}?t=${startSeconds}` : url,
    decisionUrl: lead?.event_decision_id ? `/decisions/${encodeURIComponent(lead.event_decision_id)}` : null,
    decisionId: lead?.event_decision_id || null,
    subject: lead?.primary_theme || null,
    // Only the record's own id is followed, under the place's own name: a town is never matched by its name.
    placeId: (m.jurisdiction_place_name && m.jurisdiction_id) || null,
    townName: (m.jurisdiction_id && placeName(m.jurisdiction_place_name, null)) || null,
    stateCode: m.state_code || null,
  }
}

/** The same meeting on its own town's page (#5542): the town isn't named again, and the public body's own name is. */
export function townPost(m: MeetingCard): FeedPost {
  const post = meetingPost(m)
  const name = clean(m.title)
  return {
    ...post,
    place: '',
    placeUrl: null,
    savedPlace: post.place,
    body: name && !post.headline.toLowerCase().includes(name.toLowerCase()) ? name : post.body,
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
    placeUrl: null,
    body: null,
    topic: null,
    headline: clean(m.headline_title) || plainMeetingTitle(m.title) || 'Public meeting',
    sentence: clean(m.headline_summary) || null,
    excerpt: m.excerpt,
    excerptLabel: topicName,
    outcome: null,
    vote: null,
    why: `Because you follow ${topicName}`,
    note: null,
    videoId: m.youtube_id || m.video_id,
    startSeconds: m.start_seconds ?? null,
    meetingUrl: meetingPageHref({ ...ref, startSeconds: m.start_seconds }) ?? null,
    decisionUrl: null,
    decisionId: null,
    subject: topicName,
    placeId: null,
    townName: null,
    stateCode: null,
  }
}

/** A minutes-compared card from the lenses. */
export function lensPost(c: ApiCard, index: number): FeedPost {
  const url = c.url ?? null
  const internal = url ? (internalMeetingUrl(url) ?? url) : null
  return {
    key: url ?? `lens-${index}-${c.headline}`,
    date: c.date ?? null,
    place: placeName(c.jurisdiction, c.state_code),
    placeUrl: null,
    body: c.meeting_type ?? null,
    topic: null,
    headline: c.headline,
    sentence: null,
    excerpt: c.description ?? null,
    excerptLabel: c.description ? c.description_label ?? null : null,
    outcome: null,
    vote: null,
    note: c.stats.map((s) => `${s.value} ${s.label}`).join(' · ') || null,
    videoId: c.video_id ?? null,
    startSeconds: startOf(url),
    meetingUrl: internal?.startsWith('/decisions/') ? null : internal,
    decisionUrl: internal?.startsWith('/decisions/') ? internal : null,
    decisionId: decisionIdFromUrl(internal),
    subject: null,
    placeId: null,
    townName: null,
    stateCode: null,
  }
}

/** The card in the reader's own feed: why it is there in place of Follow, as the town is already theirs. */
export function ownPost(post: FeedPost, why: string | null): FeedPost {
  return { ...post, why, placeId: null, townName: null }
}
