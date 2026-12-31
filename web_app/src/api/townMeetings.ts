import { fetchMeetings } from './meetings'

/** How many of a town's newest meetings are read: enough to find two or three with a decision between the ones without. */
const LATEST = 20

/** A town's newest meetings: one request, for every place that says what the town decided (#5791). */
export const townMeetingsQuery = (id: string) => ({
  queryKey: ['town', 'latest-meetings', id],
  queryFn: () => fetchMeetings({ jurisdictionId: id, sort: 'recent', limit: LATEST }).then((r) => r.items),
  staleTime: 5 * 60_000,
})
