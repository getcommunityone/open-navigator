// Pure helpers for the search page's "Body" filter (#2823).
import type { MeetingBody } from '../api/meetings'

/** The body to apply: '' without a city or when it isn't one of the place's bodies.
 *  While the place's list is still loading (`bodies` undefined) the value is kept. */
export function sanitizeBody(value: string, city: string, bodies: MeetingBody[] | undefined): string {
  if (!value || !city) return ''
  if (!bodies) return value
  return bodies.some((b) => b.body_type === value) ? value : ''
}

/** Scope label for a results tab: "Planning and zoning meetings" when a body is chosen. */
export function meetingsScopeLabel(tabLabel: string, bodyLabel: string): string {
  return bodyLabel ? `${bodyLabel} ${tabLabel.toLowerCase()}` : tabLabel
}
