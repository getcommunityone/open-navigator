// One colour rule for the v4 topic maps (#2134, owner 2026-12-06): colour by what the action MEANS for the topic's problem,
// not by its verb. "Adding evacuations" or "adopting camping rules" is a restriction whatever the verb says.
//
// On every map teal = the meetings backed the SUPPORTIVE side, red = they backed the RESTRICTIVE side. A proposition whose
// action is itself a restriction draws "for" in red and "against" in teal (the key keeps its words: "For: clear or close a
// specific encampment", with the red swatch). The direction is set by hand below, never inferred from wording. A slug that
// is not in the table keeps the original meaning (for = teal).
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
  // Homelessness and shelters (owner-confirmed 2026-12-06): helping people is support; enforcement and removal restricts.
  'homelessness-and-shelters.p1-continue-existing': support('keeps shelter, housing and services running for people experiencing homelessness'),
  'homelessness-and-shelters.p2-add-new-capacity': support('adds shelter, housing or service capacity for people experiencing homelessness'),
  'homelessness-and-shelters.p3-camping-rules': restrict('camping rules limit where people can stay, even when worded as "adopt" or "tighten"'),
  'homelessness-and-shelters.p4-clear-encampment': restrict('clearing an encampment removes people from a site, even when worded as an action to take'),
  'homelessness-and-shelters.p5-site': support('approving a shelter, service or housing site adds help for people experiencing homelessness'),
  'homeless-encampments.p1-camping-rules': restrict('camping rules limit where people can stay, even when worded as "adopt" or "tighten"'),
  'homeless-encampments.p2-clear-encampment': restrict('clearing an encampment removes people from a site, even when worded as an action to take'),
  'homeless-encampments.p3-site': support('approving a shelter, service or housing site adds help for people experiencing homelessness'),
  // Data centers: allowing the project is support (today's meaning); a requirement placed on it is a restriction.
  'data-centers.p1-approve-project': support('allows the named data center project'),
  'data-centers.p2-siting': support('allows a data center at the proposed place'),
  'data-centers.p3-mitigation': restrict('water, power or utility-rate requirements are conditions on the data center'),
  // Proposed, owner to confirm.
  'license-plate-readers.p1-procure': support('buying, renewing or expanding readers allows the technology', true),
  'license-plate-readers.p2-limits': restrict('retention and sharing limits restrict how reader data is used', true),
  'license-plate-readers.p3-remove': restrict('removing readers takes the technology away', true),
  'short-term-rentals.p1-permit': support('approving a permit allows a short-term rental', true),
  'short-term-rentals.p2-operating-rules': restrict('tighter operating rules restrict rentals', true),
  'short-term-rentals.p3-moratorium-cap': restrict('a moratorium or cap restricts how many rentals there can be', true),
  'traffic-safety.p1-install-measure': support('installs a crosswalk, signal, sign or calming measure that adds safety', true),
  'traffic-safety.p2-lower-speed-limit': restrict('a lower speed limit restricts how fast drivers may go', true),
  'traffic-safety.p3-safety-plan': support('adopting a safety plan adds a safety program', true),
  'traffic-safety.p4-location-design': support('approving the location or design lets a safety measure go ahead', true),
}

/** Which side "for" is drawn on: 'restrict' draws it red, anything else (and any slug not in the table) teal. */
export const propositionDirection = (slug: string | null | undefined): PropositionDirection =>
  (slug && PROPOSITION_DIRECTION[slug]?.direction) || 'support'

/** True where the proposition's action is itself a restriction, so for = red and against = teal. */
export const restrictsTopic = (slug: string | null | undefined): boolean => propositionDirection(slug) === 'restrict'
