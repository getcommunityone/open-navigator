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
  'homeless-encampments.p1-camping-rules': restrict('camping rules are enforcement against people experiencing homelessness, even when worded as "adopt"'),
  'homeless-encampments.p2-clear-encampment': restrict('clearing an encampment removes people experiencing homelessness'),
  'homeless-encampments.p3-site': support('approving a shelter, service or housing site adds help for people experiencing homelessness'),
  // Data centers: against a data center is red (owner, 2026-12-06, #2167), as on the speaker maps; so approving the project
  // or its site is teal, and conditions placed on the project are red.
  'data-centers.p1-approve-project': support('against a data center is red (owner), so approving the project draws teal'),
  'data-centers.p2-siting': support('against a data center is red (owner), so approving the proposed site draws teal'),
  'data-centers.p3-mitigation': restrict('water, power or utility-rate requirements are conditions on the data center'),
  // Flock and license plate readers: more surveillance of residents is red; limits and removal are green.
  'license-plate-readers.p1-procure': restrict('buying, renewing or expanding readers adds surveillance of residents'),
  'license-plate-readers.p2-limits': support('retention and sharing limits protect residents\' data'),
  'license-plate-readers.p3-remove': support('removing readers ends the surveillance'),
  // Short-term rentals: permitting operators is red; rules, caps and moratoriums that protect neighbours and housing are green.
  'short-term-rentals.p1-permit': restrict('a permit sides with the rental operator over neighbours and long-term housing'),
  'short-term-rentals.p2-operating-rules': support('operating rules protect neighbours'),
  'short-term-rentals.p3-moratorium-cap': support('a moratorium or cap protects neighbourhoods and long-term housing'),
  // Traffic safety: measures that protect people on the street are green.
  'traffic-safety.p1-install-measure': support('a crosswalk, signal, sign or calming measure protects people on the street'),
  'traffic-safety.p2-lower-speed-limit': support('a lower speed limit protects pedestrians, cyclists and neighbours'),
  'traffic-safety.p3-safety-plan': support('a safety plan protects people on the street'),
  'traffic-safety.p4-location-design': support('approving the location or design lets a safety measure go ahead'),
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
