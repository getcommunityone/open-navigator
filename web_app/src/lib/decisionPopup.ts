/** Link builder for the Civic Decisions Map popup (`DecisionsMapPage`). Kept beside
 *  `placePopup.ts` so the GEOID validation and href are unit-tested (#1158). */

import { MAP_POPUP_OPTIONS } from './mapPopup'

const GEOID_RE = /^(\d{5}|\d{7})$/

/** Shared auto-pan padding from `mapPopup.ts`, reused on the decisions map popup. */
export const DECISION_POPUP_OPTIONS = {
  ...MAP_POPUP_OPTIONS,
}

/** Meetings page href for a decision pin's Census GEOID (5 digits for a county,
 *  7 for a place), or `null` when missing or malformed so no dead button renders. */
export function decisionMeetingsHref(geoid: string | null | undefined): string | null {
  const trimmed = (geoid ?? '').trim()
  if (!GEOID_RE.test(trimmed)) return null
  return `/jurisdiction/${encodeURIComponent(trimmed)}/meetings`
}
