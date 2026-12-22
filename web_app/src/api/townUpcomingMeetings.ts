// A town's next public meetings (GET /api/places/{id}/upcoming-meetings, #4400).
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'
import type { UpcomingItem } from './topicUpcoming'

export type MeetingParticipation = {
  meetings_page_url?: string | null
  meeting_notice_url?: string | null
  in_person_instructions?: string | null
  venue_address?: string | null
  parking_instructions?: string | null
  written_comment_accepted?: boolean | null
  written_comment_email?: string | null
  written_comment_url?: string | null
  written_comment_instructions?: string | null
  supplemental_info_instructions?: string | null
  public_comment_rules?: string | null
  broadcast_info?: string | null
  facebook_url?: string | null
  youtube_url?: string | null
  source_url: string
  checked_date: string
}

export type UpcomingMeeting = components['schemas']['UpcomingMeeting']
export type UpcomingMeetings = components['schemas']['UpcomingMeetings'] & {
  participation?: MeetingParticipation | null
}

/** Soonest first. Empty means we hold none, not that none are planned. */
export async function fetchTownUpcomingMeetings(jurisdictionId: string, limit = 10): Promise<UpcomingMeetings> {
  return withSpan(
    'town_upcoming_meetings',
    async () => (await api.get<UpcomingMeetings>(`/places/${encodeURIComponent(jurisdictionId)}/upcoming-meetings`, { params: { limit } })).data,
    { 'place.id': jurisdictionId },
  )
}

/** The calendar entry the meeting buttons take (MeetingActions): the meeting, its place and where to read the notice. */
export function asUpcomingItem(m: UpcomingMeeting, place: { name: string; state_code?: string | null; state?: string | null }): UpcomingItem {
  return {
    upcoming_id: m.upcoming_meeting_id,
    kind: 'meeting',
    match_basis: 'official_notice',
    date: m.date,
    time: m.time ?? null,
    jurisdiction_name: place.name,
    state_code: (place.state_code ?? '').toUpperCase(),
    state: place.state ?? null,
    body_name: m.body_name ?? null,
    title: m.title,
    location: m.location ?? null,
    source_url: m.agenda_url ?? m.source_url ?? '',
    source_label: m.agenda_url ? 'Agenda' : 'Meeting notice',
    matched_text: '',
    prior_meeting_date: null,
    prior_url: null,
    tentative: m.tentative ?? false,
  }
}
