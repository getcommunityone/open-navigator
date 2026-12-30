/**
 * The topics the data explorer lists under "In a meeting" (#5286): those with questions in `public.topic_question`.
 * A topic's questions themselves always come from the API.
 */
export interface MeetingTopic {
  slug: string
  label: string
  /** "Meetings where {subject} came up". */
  subject: string
  /** "Meetings that mentioned {mentioned}", where it isn't the subject. */
  mentioned?: string
  /** "Traffic safety comes up", where most topics "come up". */
  singular?: boolean
}

export const MEETING_TOPICS: MeetingTopic[] = [
  { slug: 'data-centers', label: 'Data centers', subject: 'a data center', mentioned: 'data centers' },
  { slug: 'license-plate-readers', label: 'Flock and license plate readers', subject: 'license plate readers' },
  { slug: 'access-to-health-care', label: 'Access to health care', subject: 'access to health care', singular: true },
  { slug: 'homelessness-and-shelters', label: 'Homelessness and shelters', subject: 'homelessness' },
  { slug: 'jobs-and-workforce', label: 'Jobs and workforce', subject: 'jobs and workforce' },
  { slug: 'short-term-rentals', label: 'Short-term rentals', subject: 'short-term rentals' },
  { slug: 'traffic-safety', label: 'Traffic safety', subject: 'traffic safety', singular: true },
  { slug: 'entertainment', label: 'Entertainment', subject: 'entertainment', singular: true },
]

/** The URL parameter naming the topic the explorer's map shows; absent, the census map. */
export const MEETING_PARAM = 'meeting'

export const meetingTopic = (slug: string | null | undefined): MeetingTopic | null => MEETING_TOPICS.find((t) => t.slug === slug) ?? null
