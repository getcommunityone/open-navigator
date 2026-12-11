// The What's New rail's card (#509, #2095), kept out of the page so it is tested on its own.
import type { MeetingCard } from '../api/meetings'
import type { ApiCard } from '../components/StoryLenses'
import { meetingPageHref } from '../lib/meetingHref'
import { AI_SUMMARY_LABEL, pickHeadline } from '../components/HeadlineSummary'

// "What's New" rail renders the most recent meetings in the same tiles the topic
// lenses use — regardless of whether the meeting produced a decision. Stat chips
// are shown only when there's a genuine count (no fabricated/zero filler).
//
// A meeting that is transcribed but not analyzed yet (analyzed === false, #509)
// says so ("Not yet analyzed"), shows no decision/topic counts (none exist yet),
// links to its recording (there is no meeting page), and — when its transcript
// matched a curated topic or question — quotes that verbatim <mark>ed passage.
export const NOT_ANALYZED = 'Not yet analyzed'

export function meetingHref(m: MeetingCard): string | undefined {
  // #3069: always our own meeting page (video on top, summary below), never an off-site recording.
  return meetingPageHref({ meetingId: m.analyzed !== false ? m.meeting_id : null, videoId: m.video_id, url: m.video_url }) ?? undefined
}

export function meetingToCard(m: MeetingCard): ApiCard {
  const analyzed = m.analyzed !== false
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
      description_label: AI_SUMMARY_LABEL,
      status: AI_SUMMARY_LABEL,
    }
  }
  return {
    headline: m.title || 'Untitled meeting',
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
