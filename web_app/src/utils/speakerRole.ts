/**
 * The kind of speaker a served role names (#1675), for the role chip on every quoted speaker. One place maps the served
 * words to a kind, so the story's quote lists, the home map's hover card and the video player agree.
 *
 * A role is read only from the served role text, and only when the whole text names a kind. It is never guessed from a
 * name, from the quote, or from a word inside a longer phrase. A served role that is none of the named kinds ("Expert",
 * "Business owner", "Other", "Resident, former mayor") is `other` and keeps its own words; a missing role or "Not stated"
 * is `unknown`.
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

/**
 * A kind is read from the whole served value, never from a word inside a longer phrase. "Resident, former mayor",
 * "Former council member" and "Developer's neighbor" each mention a kind without being one, and a private person must
 * never be drawn as an official or as staff because a word matched. Such a value is `other` and keeps its own words.
 *
 * The one thing allowed before the kind's word is a place or a body: "City resident", "County commissioner",
 * "School board member", "Planning staff".
 */
const PLACE_WORD = '(?:local|area|nearby|city|county|town|township|village|borough|parish|state|district|school|planning|zoning|municipal)'
const whole = (words: string) => new RegExp(`^(?:${PLACE_WORD}\\s+)*(?:${words})$`, 'i')

const STAFF = whole('staff|staff members?')
// A job title alone ("Attorney", "Manager") could be anyone's; it is staff only with the government named before it.
const STAFF_TITLED = new RegExp(`^(?:${PLACE_WORD}\\s+)+(?:manager|clerk|attorney|planner|engineer|administrator)$`, 'i')
const APPLICANT = whole('applicants?|developers?|applicant or developer|applicant\\/developer|petitioners?')
const OFFICIAL = whole(
  'officials?|elected officials?|council ?(?:member|man|woman|person)|councill?or|alder(?:man|woman|person)|mayor(?: pro tem)?|vice mayor|commissioner|supervisor|trustee|board member|select(?:man|woman|person)',
)
const ADVOCACY = whole('advocacy|advocacy groups?|advocacy organi[sz]ations?|advocates?')
const RESIDENT = whole('residents?|community members?|citizens?|neighbou?rs?')

/** The served words, tidied: one space between words, no edge space. */
const tidy = (role: string) => role.replace(/\s+/g, ' ').trim()

/** The more specific served words after the generic kind, when they say more ("Official · Mayor"). */
const withOffice = (generic: string, served: string) => (served.toLowerCase() === generic.toLowerCase() ? generic : `${generic} · ${served}`)

/** Maps a served role to its kind and the chip's words. */
export function speakerRole(role: string | null | undefined): SpeakerRole {
  const served = tidy(role ?? '')
  if (!served || MISSING.test(served)) return { kind: 'unknown', label: ROLE_NOT_ON_RECORD }
  if (STAFF.test(served) || STAFF_TITLED.test(served)) return { kind: 'staff', label: withOffice('Staff', served) }
  if (APPLICANT.test(served)) return { kind: 'applicant', label: 'Applicant or developer' }
  if (OFFICIAL.test(served)) return { kind: 'official', label: withOffice('Official', served) }
  if (ADVOCACY.test(served)) return { kind: 'advocacy', label: 'Advocacy group' }
  if (RESIDENT.test(served)) return { kind: 'resident', label: 'Resident' }
  return { kind: 'other', label: served }
}
