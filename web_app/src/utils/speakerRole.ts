/**
 * The kind of speaker a served role names (#1675), for the role chip on every quoted speaker. One place maps the served
 * words to a kind, so the story's quote lists, the home map's hover card and the video player agree.
 *
 * A role is read only from the served role text. It is never guessed from a name or from the quote. A served role that is
 * none of the named kinds ("Expert", "Business owner", "Other") is `other` and keeps its own words; a missing role or
 * "Not stated" is `unknown`.
 */
export type SpeakerRoleKind = 'resident' | 'official' | 'staff' | 'applicant' | 'advocacy' | 'other' | 'unknown'

export interface SpeakerRole {
  kind: SpeakerRoleKind
  /** The chip's words. */
  label: string
}

export const ROLE_NOT_ON_RECORD = 'Role not on record'

/** Served values that only say the role is missing. */
const MISSING = /^(not stated|not on record|not recorded|unknown|unclear|n\/?a|none|unspecified)$/i

// Staff is tested before official: "city staff" and "city manager" name an employee, not an elected or appointed member.
const STAFF = /\b(staff|city manager|county manager|town manager|clerk)\b/i
const APPLICANT = /\b(applicant|developer|petitioner)\b/i
const OFFICIAL =
  /\b(official|elected|council ?(member|man|woman|person)|councilor|councillor|alderman|alderwoman|alderperson|mayor|commissioner|supervisor|trustee|board member|selectman|selectperson)\b/i
const ADVOCACY = /\b(advocacy|advocate)\b/i
const RESIDENT = /\b(residents?|community member|citizen|neighbor)\b/i

/** The served words, tidied: one space between words, no edge space. */
const tidy = (role: string) => role.replace(/\s+/g, ' ').trim()

/** The more specific served words after the generic kind, when they say more ("Official · Mayor"). */
const withOffice = (generic: string, served: string) => (served.toLowerCase() === generic.toLowerCase() ? generic : `${generic} · ${served}`)

/** Maps a served role to its kind and the chip's words. */
export function speakerRole(role: string | null | undefined): SpeakerRole {
  const served = tidy(role ?? '')
  if (!served || MISSING.test(served)) return { kind: 'unknown', label: ROLE_NOT_ON_RECORD }
  if (STAFF.test(served)) return { kind: 'staff', label: withOffice('Staff', served) }
  if (APPLICANT.test(served)) return { kind: 'applicant', label: 'Applicant or developer' }
  if (OFFICIAL.test(served)) return { kind: 'official', label: withOffice('Official', served) }
  if (ADVOCACY.test(served)) return { kind: 'advocacy', label: 'Advocacy group' }
  if (RESIDENT.test(served)) return { kind: 'resident', label: 'Resident' }
  return { kind: 'other', label: served }
}
