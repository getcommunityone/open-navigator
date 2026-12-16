/**
 * A resident's request about a quote of theirs (#1064): claim it under their name, correct it, hide their name, remove
 * the quote, or send feedback. The rules mirror `api/routes/speaker_claims.py` (`SpeakerClaimIn`), so the form says
 * what is missing before it sends. Every request is stored pending; a moderator decides, and nothing changes on the
 * site until then.
 */
import api from './api'

export type SpeakerClaimAction = 'claim' | 'correct' | 'hide' | 'remove' | 'feedback'

export const SPEAKER_CLAIM_ACTIONS: readonly { action: SpeakerClaimAction; label: string; help: string }[] = [
  { action: 'claim', label: 'Show my full name or organization', help: 'We show it with your quote once a moderator checks it.' },
  { action: 'correct', label: 'Correct who said it', help: 'Tell us the right name, or what is wrong.' },
  { action: 'hide', label: 'Hide my name', help: 'Your quote stays, shown as "A resident".' },
  { action: 'remove', label: 'Remove this quote', help: 'The quote comes off the site. The link to the public recording stays.' },
  { action: 'feedback', label: 'Send feedback', help: 'Anything else about how we show this quote.' },
]

export interface SpeakerClaimForm {
  action: SpeakerClaimAction
  confirmsMeeting: boolean
  gist: string
  displayName: string
  note: string
}

export const EMPTY_SPEAKER_CLAIM_FORM: SpeakerClaimForm = {
  action: 'claim',
  confirmsMeeting: false,
  gist: '',
  displayName: '',
  note: '',
}

/** Same lengths as the API. */
export const SPEAKER_CLAIM_LIMITS = { gist: 2000, displayName: 200, note: 4000 } as const

const clean = (v: string): string => v.split(/\s+/).filter(Boolean).join(' ')

/** Do claim and correct need the meeting confirmed and the gist (so a moderator can check the recording)? */
export const needsVerification = (a: SpeakerClaimAction): boolean => a === 'claim' || a === 'correct'

/** Which fields the form shows for an action. */
export function fieldsFor(a: SpeakerClaimAction): { verify: boolean; name: boolean; note: boolean } {
  return { verify: needsVerification(a), name: a === 'claim' || a === 'correct', note: true }
}

/** The first problem with the form, in plain words, or null when it can be sent. */
export function speakerClaimProblem(f: SpeakerClaimForm): string | null {
  const gist = clean(f.gist)
  const name = clean(f.displayName)
  const note = clean(f.note)
  if (gist.length > SPEAKER_CLAIM_LIMITS.gist) return `Keep the gist under ${SPEAKER_CLAIM_LIMITS.gist} characters.`
  if (name.length > SPEAKER_CLAIM_LIMITS.displayName) return `Keep the name under ${SPEAKER_CLAIM_LIMITS.displayName} characters.`
  if (note.length > SPEAKER_CLAIM_LIMITS.note) return `Keep the note under ${SPEAKER_CLAIM_LIMITS.note} characters.`
  if (needsVerification(f.action)) {
    if (!f.confirmsMeeting) return 'Confirm that you spoke at this meeting.'
    if (!gist) return 'Tell us the gist of what you said, so we can check it against the recording.'
  }
  if (f.action === 'claim' && !name) return 'Add the full name or organization to show.'
  if (f.action === 'correct' && !name && !note) return 'Add the right name, or a note saying what is wrong.'
  if (f.action === 'feedback' && !note) return 'Write your feedback.'
  return null
}

/** The request body `POST /api/people/comments/{id}/claim` takes. Hide and remove never send a name. */
export function speakerClaimBody(f: SpeakerClaimForm): {
  requested_action: SpeakerClaimAction
  confirms_meeting: boolean
  gist: string | null
  display_name: string | null
  note: string | null
} {
  const fields = fieldsFor(f.action)
  return {
    requested_action: f.action,
    confirms_meeting: fields.verify ? f.confirmsMeeting : false,
    gist: fields.verify ? clean(f.gist) || null : null,
    display_name: fields.name ? clean(f.displayName) || null : null,
    note: clean(f.note) || null,
  }
}

/** What the reader sees when the request fails. */
export function speakerClaimError(err: unknown): string {
  const res = (err as { response?: { status?: number; data?: { detail?: unknown } } })?.response
  const detail = res?.data?.detail
  if (res?.status === 401) return 'Please sign in again, then send your request.'
  if (res?.status === 404) return "We couldn't find this quote any more."
  if (res?.status === 429 && typeof detail === 'string') return detail
  if (res?.status === 422) return 'Some of the form is missing. Check it and try again.'
  return "Your request couldn't be sent. Please try again later."
}

export async function submitSpeakerClaim(commentId: string, f: SpeakerClaimForm): Promise<void> {
  await api.post(`/people/comments/${encodeURIComponent(commentId)}/claim`, speakerClaimBody(f))
}
