/**
 * #3025: the words a unit-readings map needs for each topic it covers. "For" and "against" point the way the reading
 * question points (`llm.typesafe.unit_reading`: `QUESTIONS` for data centers, `TOPICS` for the rest); the words here
 * restate that and never invent a direction. A topic with no entry here has no unit readings, and its map is not asked
 * for them. `unitReadingTopics.test.ts` holds the list to the questions' topics.
 */
export interface UnitReadingTopicWords {
  /** "46 meetings where {subject} came up." */
  subject: string
  /** Whether `subject` reads as a plural ("about them") or a singular ("about it"). */
  plural: boolean
  /** The headline's object: "The public mostly opposed {leanSubject}". Absent: the map's own subject words. */
  leanSubject?: string
  /** What "for" and "against" mean on this topic, for "How to read this map". Absent where the words say it already. */
  sidesMean?: string
}

export const DATA_CENTERS_UNIT_WORDS: UnitReadingTopicWords = { subject: 'data centers', plural: true }

export const UNIT_READING_TOPICS: Record<string, UnitReadingTopicWords> = {
  'data-centers': DATA_CENTERS_UNIT_WORDS,
  'short-term-rentals': {
    subject: 'short-term rentals',
    plural: true,
    leanSubject: 'allowing short-term rentals',
    sidesMean: 'For = allowing short-term rentals (a permit approved, fewer limits). Against = denying, capping or restricting them.',
  },
  'license-plate-readers': {
    subject: 'license plate readers',
    plural: true,
    sidesMean:
      'For = buying, keeping or expanding the readers. Against = removing, refusing or pausing them. Asking only for limits on the data is not counted as a side.',
  },
  'homelessness-and-shelters': {
    subject: 'homelessness or shelters',
    plural: false,
    leanSubject: 'shelter, housing or services for homeless people',
    sidesMean:
      'For = funding, opening or keeping a shelter, housing or services for homeless people. Against = stopping, moving or not funding one. Asking for a camp to be cleared or for a camping ban is not counted as a side.',
  },
  'traffic-safety': {
    subject: 'street safety',
    plural: false,
    leanSubject: 'street safety measures',
    sidesMean:
      'For = asking for a street safety measure (a crosswalk, stop sign, speed hump, lower speed limit, enforcement). Against = opposing one. Describing a danger without asking for anything is not counted as a side.',
  },
  'access-to-health-care': {
    subject: 'access to health care',
    plural: false,
    leanSubject: 'health care services',
    sidesMean: 'For = funding, opening or keeping a health care service. Against = stopping, closing or not funding one.',
  },
  'jobs-and-workforce': {
    subject: 'jobs and the workforce',
    plural: true,
    leanSubject: 'jobs and workforce measures',
    sidesMean:
      'For = funding or approving a jobs or workforce measure, or backing a project for its jobs. Against = stopping or cutting one. Doubting promised jobs without asking for anything is not counted as a side.',
  },
}

/** The topic's words, or null when the unit readings do not cover it. */
export function unitReadingWords(slug: string | null | undefined): UnitReadingTopicWords | null {
  return (slug && UNIT_READING_TOPICS[slug]) || null
}
