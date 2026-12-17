// One colour rule for the v4 topic maps (#2134, owner 2026-12-06): colour by what the action MEANS for the people the topic
// is about, never by its verb. Owner: "green is pro homeless, green is anti developer". So on every map:
//   teal (green) = the meetings backed the side that protects residents, neighbours and vulnerable people;
//   red          = they backed the side that favours developers and outside operators, enforcement or surveillance.
// "Adding evacuations" or "adopting camping rules" is red whatever the verb says.
//
// `support` means for = teal, `restrict` means for = red (against takes the other colour). The key keeps its words ("For:
// clear or close a specific encampment", with the red swatch). The direction is set by hand below, never inferred from
// wording. A slug that is not in the table keeps the original meaning (for = teal).
//
// Slugs are the registry's (packages/llm/src/llm/typesafe/propositions.py); the API sends the one the map reads as
// `proposition` on the positions and places responses.

export type PropositionDirection = 'support' | 'restrict'

interface Entry {
  direction: PropositionDirection
  reason: string
  /** Proposed by the developer, not yet confirmed by the owner. */
  proposed?: boolean
}

const support = (reason: string, proposed = false): Entry => ({ direction: 'support', reason, ...(proposed ? { proposed } : {}) })
const restrict = (reason: string, proposed = false): Entry => ({ direction: 'restrict', reason, ...(proposed ? { proposed } : {}) })

export const PROPOSITION_DIRECTION: Readonly<Record<string, Entry>> = {
  // Homelessness and shelters: helping people experiencing homelessness is green; enforcement and removal is red.
  'homelessness-and-shelters.p1-continue-existing': support('keeps shelter, housing and services running for people experiencing homelessness'),
  'homelessness-and-shelters.p2-add-new-capacity': support('adds shelter, housing or service capacity for people experiencing homelessness'),
  'homelessness-and-shelters.p3-camping-rules': restrict('camping rules are enforcement against people experiencing homelessness, even when worded as "adopt"'),
  'homelessness-and-shelters.p4-clear-encampment': restrict('clearing an encampment removes people experiencing homelessness, even when worded as an action to take'),
  'homelessness-and-shelters.p5-site': support('approving a shelter, service or housing site adds help for people experiencing homelessness'),
  // #2102: proposed for the owner to confirm.
  'homelessness-and-shelters.p6-relocate-out': restrict('sending people out of town or limiting help to local residents removes people experiencing homelessness', true),
  'homeless-encampments.p1-camping-rules': restrict('camping rules are enforcement against people experiencing homelessness, even when worded as "adopt"'),
  'homeless-encampments.p2-clear-encampment': restrict('clearing an encampment removes people experiencing homelessness'),
  'homeless-encampments.p3-site': support('approving a shelter, service or housing site adds help for people experiencing homelessness'),
  // Data centers: against a data center is red (owner, 2026-12-06, #2167), as on the speaker maps; so approving the project
  // or its site is teal, and conditions placed on the project are red.
  'data-centers.p1-approve-project': support('against a data center is red (owner), so approving the project draws teal'),
  'data-centers.p2-siting': support('against a data center is red (owner), so approving the proposed site draws teal'),
  'data-centers.p3-mitigation': restrict('water, power or utility-rate requirements are conditions on the data center'),
  // Flock and license plate readers (owner, 2026-12-14, #3534): against the cameras is red, as against a data center is;
  // so wanting the cameras draws teal, and limits on the data or removing the readers (the side against them) draw red.
  'license-plate-readers.p1-procure': support('against the cameras is red (owner), so buying, renewing or expanding readers draws teal'),
  'license-plate-readers.p2-limits': restrict('limits on the data are the side against the cameras, which is red (owner)'),
  'license-plate-readers.p3-remove': restrict('removing readers is the side against the cameras, which is red (owner)'),
  // Short-term rentals: permitting operators is red; rules, caps and moratoriums that protect neighbours and housing are green.
  'short-term-rentals.p1-permit': restrict('a permit sides with the rental operator over neighbours and long-term housing'),
  'short-term-rentals.p2-operating-rules': support('operating rules protect neighbours'),
  'short-term-rentals.p3-moratorium-cap': support('a moratorium or cap protects neighbourhoods and long-term housing'),
  // Traffic safety: measures that protect people on the street are green.
  'traffic-safety.p1-install-measure': support('a crosswalk, signal, sign or calming measure protects people on the street'),
  'traffic-safety.p2-lower-speed-limit': support('a lower speed limit protects pedestrians, cyclists and neighbours'),
  'traffic-safety.p3-safety-plan': support('a safety plan protects people on the street'),
  'traffic-safety.p4-location-design': support('approving the location or design lets a safety measure go ahead'),
  // #3346 (2026-12-12): the questions that replace the one-sided ones. Directions follow the rules above; the traffic and
  // data center incentive ones are proposed for the owner to confirm.
  'data-centers.q-incentive': support('a tax break is for the data center; against a data center is red (owner), so for draws teal', true),
  'license-plate-readers.q-cameras': support('against the cameras is red (owner, #3534), so wanting them draws teal'),
  'short-term-rentals.q-restrict': support('caps, moratoriums and operating rules protect neighbours and long-term housing'),
  'homelessness-and-shelters.q-enforcement': restrict('clearing camps or banning camping is enforcement against people experiencing homelessness'),
  'homelessness-and-shelters.q-spending': support('more shelter, housing and services helps people experiencing homelessness'),
  'traffic-safety.q-cameras': support('speed and red-light cameras are a safety measure for people on the street', true),
  'traffic-safety.q-lanes': support('bike lanes, sidewalks and road diets protect people walking and cycling', true),
  'traffic-safety.q-street-change': support('closures, speed humps and stop signs protect neighbours on the street', true),
}

/** Which side "for" is drawn on: 'restrict' draws it red, anything else (and any slug not in the table) teal. */
export const propositionDirection = (slug: string | null | undefined): PropositionDirection =>
  (slug && PROPOSITION_DIRECTION[slug]?.direction) || 'support'

/** True where the proposition's action is itself a restriction, so for = red and against = teal. */
export const restrictsTopic = (slug: string | null | undefined): boolean => propositionDirection(slug) === 'restrict'

/** The reserved `?proposition=` value for "All questions" (#2592): every question of the topic, merged by colour. */
export const ALL_QUESTIONS = 'all'

/** True when every question has a hand-set direction above, so the topic can be read as All questions (the API's rule). */
export const mergesByColour = (slugs: readonly string[] | null | undefined): boolean =>
  Boolean(slugs?.length) && slugs!.every((s) => s in PROPOSITION_DIRECTION)

/**
 * For each topic that merges by colour, the question whose "for" means the same as the topic's own "for"
 * (`TOPIC_POSITIONS[...].forMeans`): "For = buying, keeping or expanding the cameras" is the procure question's "for". Set by
 * hand; the side teal stands for is then worked out from that question's direction above, so the two can't disagree (#4365).
 */
const TOPIC_FOR_QUESTION: Readonly<Record<string, string>> = {
  'data-centers': 'data-centers.p1-approve-project',
  'homelessness-and-shelters': 'homelessness-and-shelters.p5-site',
  'homeless-encampments': 'homeless-encampments.p2-clear-encampment',
  'license-plate-readers': 'license-plate-readers.p1-procure',
  flock: 'license-plate-readers.p1-procure', // the home Flock card shares the plate-reader topic
  'short-term-rentals': 'short-term-rentals.p1-permit',
  'traffic-safety': 'traffic-safety.p1-install-measure',
}

/**
 * Which of the topic's own sides the teal colour stands for in the All questions reading (#2839). There the API's `for` is
 * the teal side and `against` the red side (#2592). The headline's words say `for` is for the topic itself ("for the
 * cameras"), so where teal is the topic's `against` side the counts are swapped back before a title is chosen.
 *
 * Never a second hand-set table: when #3534 made "against the cameras" red, one was left behind, and the headline said
 * America loves the cameras while 70 of 90 meetings were against them (#4365).
 */
export const ALL_QUESTIONS_TEAL_SIDE: Readonly<Record<string, 'for' | 'against'>> = Object.fromEntries(
  Object.entries(TOPIC_FOR_QUESTION).map(([topic, question]) => [topic, restrictsTopic(question) ? 'against' : 'for'] as const),
)

/** The lean fields an All questions answer reports by colour (teal = `for`, red = `against`). */
interface ColourSided {
  proposition?: string | null
  public_for_meetings?: number | null
  public_against_meetings?: number | null
  public_against_states?: number | null
  official_for_meetings?: number | null
  official_against_meetings?: number | null
  wider?: ReadonlyArray<{ public_for_meetings?: number | null; public_against_meetings?: number | null; public_against_states?: number | null }> | null
}

/**
 * The facts with `for` / `against` meaning the topic's own sides (#2839). Only an All questions answer for a topic whose
 * teal side is the topic's `against` side changes: its public and official for / against counts (and the wider scopes')
 * swap. `public_against_states` counts the red side's states and has no teal twin, so it is dropped (null): the basis
 * then says "nationwide" rather than a state count for the wrong side. Any other answer (one question, the v1 reading, a topic not in the table) is returned as it is.
 */
export function topicSidesFromColour<F extends ColourSided>(topicKey: string, facts: F): F
export function topicSidesFromColour<F extends ColourSided>(topicKey: string, facts: F | null | undefined): F | null | undefined
export function topicSidesFromColour<F extends ColourSided>(topicKey: string, facts: F | null | undefined): F | null | undefined {
  if (!facts || facts.proposition !== ALL_QUESTIONS || ALL_QUESTIONS_TEAL_SIDE[topicKey] !== 'against') return facts
  const swap = <T extends { public_for_meetings?: number | null; public_against_meetings?: number | null; public_against_states?: number | null }>(x: T): T => ({
    ...x,
    public_for_meetings: x.public_against_meetings,
    public_against_meetings: x.public_for_meetings,
    ...('public_against_states' in x ? { public_against_states: null } : {}),
  })
  return {
    ...swap(facts),
    official_for_meetings: facts.official_against_meetings,
    official_against_meetings: facts.official_for_meetings,
    wider: facts.wider ? facts.wider.map(swap) : facts.wider,
  }
}
