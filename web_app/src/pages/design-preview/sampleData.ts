// SAMPLE CONTENT FOR THE DESIGN PREVIEW ONLY (#2034).
//
// The owner asked for a clearly labelled mock fallback, strictly on /design-preview/*, so that a concept can still be
// judged when the local API is offline or returns nothing for a test place. It is the one exception to CLAUDE.md
// "No Fabricated Data", and these limits keep it from passing for the real record:
//   - Only design-preview code imports this file. No production page, API route or shared component reads it.
//   - It is used only when the live request fails or comes back empty, or when the URL says `?sample=1`.
//   - Every place is fictional ("Sample County", "Riverbend (sample)"), so no real government is credited with
//     something it did not do. Every card that shows sample content wears a "Sample, not real data" badge.
//   - There are no dollar amounts and no vote tallies. Counts are small round numbers marked as samples.
import type { PreviewMeeting, PreviewStory, StateCount, TopicKey } from './previewData'

const SAMPLE_PLACE = 'Riverbend (sample)'
const SAMPLE_COUNTY = 'Sample County'

export const SAMPLE_STORIES: Record<TopicKey, Omit<PreviewStory, 'key' | 'eyebrow' | 'headline' | 'dek' | 'href' | 'statLabel'>> = {
  'data-centers': {
    stat: 10,
    quote: {
      text: 'Residents asked how much water the proposed <mark>data center</mark> would use before the rezoning vote.',
      place: SAMPLE_COUNTY,
      date: null,
      url: null,
      source: 'Sample meeting',
    },
    sample: true,
  },
  surveillance: {
    stat: 10,
    quote: {
      text: 'The council discussed how long <mark>license plate reader</mark> footage is kept and who can see it.',
      place: SAMPLE_PLACE,
      date: null,
      url: null,
      source: 'Sample meeting',
    },
    sample: true,
  },
  taxes: {
    stat: 10,
    quote: {
      text: 'The board held a public hearing on the proposed <mark>property</mark> <mark>tax</mark> rate for next year.',
      place: SAMPLE_COUNTY,
      date: null,
      url: null,
      source: 'Sample decision',
    },
    sample: true,
  },
  healthcare: {
    stat: 10,
    quote: {
      text: 'Commissioners heard an update on keeping the county <mark>hospital</mark> emergency room open overnight.',
      place: SAMPLE_COUNTY,
      date: null,
      url: null,
      source: 'Sample decision',
    },
    sample: true,
  },
}

export const SAMPLE_MEETINGS: PreviewMeeting[] = [
  {
    id: 'sample-1',
    date: null,
    time: null,
    place: SAMPLE_COUNTY,
    stateCode: null,
    body: 'Board of Supervisors (sample)',
    title: 'Regular meeting: rezoning request for a proposed data center',
    sourceUrl: null,
    sourceLabel: 'Sample agenda',
    matched: 'Rezoning request for a proposed <mark>data center</mark> campus.',
    topic: 'data-centers',
    sample: true,
  },
  {
    id: 'sample-2',
    date: null,
    time: null,
    place: SAMPLE_PLACE,
    stateCode: null,
    body: 'City Council (sample)',
    title: 'Public safety committee: license plate reader contract',
    sourceUrl: null,
    sourceLabel: 'Sample agenda',
    matched: 'Renewal of the <mark>license plate reader</mark> camera contract.',
    topic: 'surveillance',
    sample: true,
  },
]

/** A handful of states with sample counts so the map has something to draw. Real state codes are needed to place tiles;
 *  the counts are invented and the map says so. */
export const SAMPLE_STATE_COUNTS: StateCount[] = [
  { state_code: 'GA', state: 'Georgia', meetings: 10 },
  { state_code: 'TX', state: 'Texas', meetings: 8 },
  { state_code: 'OH', state: 'Ohio', meetings: 6 },
  { state_code: 'VA', state: 'Virginia', meetings: 6 },
  { state_code: 'AZ', state: 'Arizona', meetings: 4 },
  { state_code: 'IN', state: 'Indiana', meetings: 4 },
  { state_code: 'WA', state: 'Washington', meetings: 2 },
  { state_code: 'MN', state: 'Minnesota', meetings: 2 },
]
