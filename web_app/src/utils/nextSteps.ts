// The "What you can do" screen (#1692): every story ends with what a reader can do next, whatever the data. It is never dropped
// when empty (see storyScreenOmit.FRAME and topicStoryScreens.planTopicScreens). Every line comes from a real record; where a
// list is missing the screen says so and does not fill it.
import type { RecordedCoverageResponse } from '../api/sitesTimeline'
import type { TopicUpcomingResponse } from '../api/topicUpcoming'
import type { TopicOrganizationsResponse } from '../api/topicOrganizations'

export type NextStepsLoad = 'loading' | 'error' | 'ready'

/** What each section of the screen shows. */
export interface NextStepsPlan {
  /** Upcoming meetings and hearings: listed when there are any, otherwise the recorded-governments section takes its place. */
  meetings: 'loading' | 'list' | 'none' | 'error'
  /**
   * Shown when no meeting is upcoming. `count`: governments in the place whose meetings we record (a count, with a link to
   * find them); `none`: no recorded meetings at all in the place; `unavailable`: the coverage could not be read; `hidden`:
   * upcoming meetings are listed instead.
   */
  governments: 'loading' | 'count' | 'none' | 'unavailable' | 'hidden'
  nonprofits: 'loading' | 'list' | 'none' | 'error'
}

export function nextStepsPlan(input: {
  upcoming: { load: NextStepsLoad; data?: TopicUpcomingResponse | null }
  nonprofits: { load: NextStepsLoad; data?: TopicOrganizationsResponse | null }
  coverage: { load: NextStepsLoad; data?: RecordedCoverageResponse | null }
}): NextStepsPlan {
  const { upcoming, nonprofits, coverage } = input
  const hasUpcoming = upcoming.load === 'ready' && upcoming.data?.available !== false && (upcoming.data?.items?.length ?? 0) > 0
  const meetings: NextStepsPlan['meetings'] =
    upcoming.load === 'loading' ? 'loading' : upcoming.load === 'error' ? 'error' : hasUpcoming ? 'list' : 'none'
  let governments: NextStepsPlan['governments']
  if (hasUpcoming) governments = 'hidden'
  else if (coverage.load === 'loading' || upcoming.load === 'loading') governments = 'loading'
  else if (coverage.load === 'error' || !coverage.data || !coverage.data.available || coverage.data.governments == null) governments = 'unavailable'
  else governments = coverage.data.governments > 0 ? 'count' : 'none'
  const np: NextStepsPlan['nonprofits'] =
    nonprofits.load === 'loading'
      ? 'loading'
      : nonprofits.load === 'error'
        ? 'error'
        : nonprofits.data && nonprofits.data.available !== false && (nonprofits.data.items?.length ?? 0) > 0
          ? 'list'
          : 'none'
  return { meetings, governments, nonprofits: np }
}

const fmt = (n: number) => n.toLocaleString('en-US')

/** The recorded-governments line, from real counts. Null unless the plan says `count` or `none`. */
export function governmentsLine(plan: NextStepsPlan['governments'], cov: RecordedCoverageResponse | null | undefined, place: string): string | null {
  const where = place === 'National' ? '' : `${place} `
  if (plan === 'none') return `No ${where}local government is in our meeting recordings yet. Many governments aren't in our recordings yet.`
  if (plan === 'count' && cov?.governments != null && cov.meetings != null) {
    const g = cov.governments
    const m = cov.meetings
    return `We record the meetings of ${fmt(g)} ${where}local ${g === 1 ? 'government' : 'governments'} (${fmt(m)} ${m === 1 ? 'meeting' : 'meetings'}). Many governments aren't in our recordings yet.`
  }
  return null
}

/** "Nothing is scheduled" line for the none-upcoming case. */
export function noMeetingsLine(place: string): string {
  return place === 'National' ? 'No upcoming meeting or hearing on this topic is on record yet.' : `No upcoming meeting or hearing on this topic is on record for ${place}.`
}

/** Where to find the governments we record: the jurisdictions search, narrowed to the place. No list is invented. */
export function governmentsHref(stateCode?: string | null, city?: string | null): string {
  const p = new URLSearchParams()
  if (stateCode) p.set('state', stateCode)
  if (stateCode && city) p.set('city', city)
  const s = p.toString()
  return s ? `/jurisdictions?${s}` : '/jurisdictions'
}

/** The window event the site header listens to, to open its "Find your town" picker. */
export const OPEN_FIND_TOWN_EVENT = 'open-navigator:find-town'

/** A government's meetings page (the route MeetingDocuments serves). */
export function governmentMeetingsHref(jurisdictionId: string): string {
  return `/jurisdiction/${encodeURIComponent(jurisdictionId)}/meetings`
}

/** Governments shown on a phone before the rest wait behind "More on this screen". */
export const PHONE_GOVERNMENTS = 3

/** The listed governments (#1916), most meetings first as the API gives them: a real list or nothing, never a stand-in. */
export function governmentsList(cov: RecordedCoverageResponse | null | undefined): { id: string; name: string; meetings: number; last: string | null; href: string }[] {
  return (cov?.governments_top ?? []).map((g) => ({ id: g.jurisdiction_id, name: g.name, meetings: g.meetings, last: g.last_meeting_year ?? null, href: governmentMeetingsHref(g.jurisdiction_id) }))
}

/** "All 97 governments →" when the list is shorter than the count; the plain search link text otherwise. */
export function allGovernmentsLabel(cov: RecordedCoverageResponse | null | undefined): string {
  return cov?.governments != null ? `All ${fmt(cov.governments)} ${cov.governments === 1 ? 'government' : 'governments'} →` : 'Find the governments we record →'
}
