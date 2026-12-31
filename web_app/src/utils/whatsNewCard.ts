// The What's New rail's card (#509, #2095), kept out of the page so it is tested on its own.
import type { MeetingCard } from '../api/meetings'
import type { ApiCard } from '../components/StoryLenses'
import { meetingPageHref } from '../lib/meetingHref'
import { vimeoEmbedUrl } from '../lib/vimeoEmbed'
import { SUMMARY_LABEL, pickHeadline } from '../components/HeadlineSummary'

// "What's New" rail renders the most recent meetings in the same tiles the topic
// lenses use — regardless of whether the meeting produced a decision. Stat chips
// are shown only when there's a genuine count (no fabricated/zero filler).
//
// A meeting that is transcribed but not analyzed yet (analyzed === false, #509)
// says so ("Not read yet", #4566), shows no decision/topic counts (none exist yet),
// links to its recording (there is no meeting page), and — when its transcript
// matched a curated topic or question — quotes that verbatim <mark>ed passage.
export const NOT_ANALYZED = 'Not read yet'

/** A meeting read from a meeting platform (#4605): agenda, minutes or video on the government's own platform. */
export function isPlatformMeeting(m: MeetingCard): boolean {
  return m.source === 'platform'
}

/** Where a platform meeting's records are, in plain words: "Posted on the government's Legistar page". */
export function platformSourceNote(m: MeetingCard): string | undefined {
  if (m.platform === 'own_website') return "Posted on the government's own website"
  return m.platform_label ? `Posted on the government's ${m.platform_label} page` : undefined
}

const GENERIC_RECORD_TITLE = /^(agenda|minutes|agenda and minutes|meeting records?|untitled meeting)$/i

/** A title that only says which file it is ("Agenda"), so it names no meeting (#5777). */
export function isGenericRecordTitle(title?: string | null): boolean {
  const t = (title ?? '').trim()
  return !t || GENERIC_RECORD_TITLE.test(t)
}

/** What was on the agenda, in its own words (#5814): "On the agenda: Rezoning on Main Street; 2027 budget". */
export function agendaLine(m: MeetingCard): string | undefined {
  return m.agenda_items && m.agenda_items.length > 0 ? `On the agenda: ${m.agenda_items.join('; ')}` : undefined
}

/** A file's name isn't a meeting's: "Agenda" alone names none (#5777). */
export function platformTitle(m: MeetingCard): string {
  return isGenericRecordTitle(m.title) ? 'Public meeting' : m.title!.trim()
}

/** Our page for a platform meeting (#5915). */
export function platformMeetingPath(platformMeetingId: string): string {
  return `/meetings/platform/${encodeURIComponent(platformMeetingId)}`
}

/** The government's own records for a platform meeting: its page there, or, where that is the Vimeo recording, its agenda or minutes. */
export function recordsLink(m: MeetingCard | null | undefined): string | null {
  if (!m || !isPlatformMeeting(m)) return null
  const page = vimeoEmbedUrl(m.source_url) ? null : m.source_url
  return page || m.agenda_url || m.minutes_url || null
}

export function meetingHref(m: MeetingCard): string | undefined {
  // #5915: a platform meeting recorded on Vimeo plays on our page. #4605: any other opens its page on the government's platform.
  if (isPlatformMeeting(m)) return m.platform_meeting_id && vimeoEmbedUrl(m.video_url) ? platformMeetingPath(m.platform_meeting_id) : m.source_url || undefined
  // #3069: always our own meeting page (video on top, summary below), never an off-site recording.
  return meetingPageHref({ meetingId: m.analyzed !== false ? m.meeting_id : null, videoId: m.video_id, url: m.video_url }) ?? undefined
}

export function meetingToCard(m: MeetingCard): ApiCard {
  const analyzed = m.analyzed !== false
  if (isPlatformMeeting(m)) {
    // #4605: labelled by the records it links to, never as transcribed or analyzed; no counts exist.
    const label = m.record_label || 'Meeting records'
    return {
      headline: platformTitle(m),
      stats: [],
      jurisdiction: m.city || m.jurisdiction || '',
      date: m.date || undefined,
      url: meetingHref(m),
      state_code: m.state_code || undefined,
      state: m.state || undefined,
      video_id: null,
      description: agendaLine(m) ?? platformSourceNote(m),
      status: label,
    }
  }
  const stats: ApiCard['stats'] = []
  if (analyzed && m.decision_count > 0)
    stats.push({ value: String(m.decision_count), label: m.decision_count === 1 ? 'Decision' : 'Decisions' })
  if (analyzed && m.question_count > 0)
    stats.push({ value: String(m.question_count), label: m.question_count === 1 ? 'Topic' : 'Topics' })
  // #2095: a meeting with no full analysis but a light AI summary shows that summary, labelled, not "Not yet analyzed".
  const light = analyzed ? null : pickHeadline(false, m)
  if (light) {
    return {
      headline: light.title,
      stats,
      jurisdiction: m.city || m.jurisdiction || '',
      date: m.date || undefined,
      url: meetingHref(m),
      state_code: m.state_code || undefined,
      state: m.state || undefined,
      video_id: m.video_id,
      description: light.summary,
      description_label: SUMMARY_LABEL,
      status: SUMMARY_LABEL,
    }
  }
  // What an analyzed meeting decided, from its own record (never written here), with the vote when one was counted.
  const lead = analyzed ? m.lead_decision : null
  const leadHeadline = lead?.decision_headline?.trim()
  if (leadHeadline && lead?.yes != null && lead.no != null && lead.yes + lead.no > 0)
    stats.unshift({ value: `${lead.yes}–${lead.no}`, label: 'Vote', tone: 'plain' })
  return {
    headline: m.title || 'Untitled meeting',
    decisions: leadHeadline ? [{ headline: leadHeadline, outcome: lead?.outcome ?? null }] : undefined,
    stats,
    jurisdiction: m.city || m.jurisdiction || '',
    date: m.date || undefined,
    url: meetingHref(m),
    state_code: m.state_code || undefined,
    state: m.state || undefined,
    video_id: m.video_id,
    description: analyzed ? undefined : m.evidence || undefined,
    description_label: analyzed ? undefined : m.evidence_label || undefined,
    status: analyzed ? undefined : NOT_ANALYZED,
  }
}
