import api from '../lib/api'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'

/**
 * The family submission form's client side (#3243): `POST /api/obituaries/submit`. Typed by hand, mirroring
 * `api/routes/obituaries.py` `ObituarySubmit`. The route is the authority (it redacts, checks the rights box strictly and
 * rate-limits); this only catches the obvious before sending, so a person sees a plain message.
 */
export type ObituaryLicense = 'CC-BY-4.0' | 'CC0'

export interface ObituaryForm {
  full_name: string
  birth_date: string
  death_date: string
  city: string
  state_code: string
  obituary_text: string
  service_date: string
  service_time: string
  service_location_name: string
  service_address: string
  service_livestream_url: string
  license_type: ObituaryLicense
  rights_confirmed: boolean
  submitter_email: string
  /** Honeypot: hidden from people, left empty by them. */
  website: string
}

export const EMPTY_FORM: ObituaryForm = {
  full_name: '',
  birth_date: '',
  death_date: '',
  city: '',
  state_code: '',
  obituary_text: '',
  service_date: '',
  service_time: '',
  service_location_name: '',
  service_address: '',
  service_livestream_url: '',
  license_type: 'CC-BY-4.0',
  rights_confirmed: false,
  submitter_email: '',
  website: '',
}

export const RIGHTS_TEXT =
  'I confirm I have the rights to this text and photo and agree to release it under a free, open community license.'

export const MAX_TEXT = 20_000
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/

export interface ObituaryPayload {
  full_name: string
  birth_date: string | null
  death_date: string
  city: string | null
  state_code: string | null
  obituary_text: string
  service_details: {
    date: string | null
    time: string | null
    location_name: string | null
    address: string | null
    livestream_url: string | null
  } | null
  license_type: ObituaryLicense
  rights_confirmed: true
  submitter_email: string
  website: string | null
}

const line = (v: string) => v.split(/\s+/).filter(Boolean).join(' ') || null

/** Check the form and build the request body; on a problem, the field and a plain message instead. */
export function buildObituaryPayload(
  f: ObituaryForm,
  today: string = new Date().toISOString().slice(0, 10),
): { ok: true; payload: ObituaryPayload } | { ok: false; errors: Partial<Record<keyof ObituaryForm, string>> } {
  const errors: Partial<Record<keyof ObituaryForm, string>> = {}
  if (!line(f.full_name)) errors.full_name = 'Enter the name of the person who died.'
  if (!ISO_DATE.test(f.death_date)) errors.death_date = 'Enter the date of death.'
  else if (f.death_date > today) errors.death_date = 'The date of death is in the future.'
  if (f.birth_date && !ISO_DATE.test(f.birth_date)) errors.birth_date = 'Enter a full date of birth, or leave it empty.'
  else if (f.birth_date && ISO_DATE.test(f.death_date) && f.birth_date > f.death_date)
    errors.birth_date = 'The date of birth is after the date of death.'
  if (f.state_code && !STATE_CODE_TO_NAME[f.state_code]) errors.state_code = 'Pick a state from the list.'
  const text = f.obituary_text.trim()
  if (!text) errors.obituary_text = 'Write the notice.'
  else if (text.length > MAX_TEXT) errors.obituary_text = `The notice is longer than ${MAX_TEXT.toLocaleString()} characters.`
  const live = f.service_livestream_url.trim()
  if (live && !/^https:\/\//i.test(live)) errors.service_livestream_url = 'The livestream link must start with https://'
  const email = f.submitter_email.trim().toLowerCase()
  if (!EMAIL_RE.test(email)) errors.submitter_email = 'Enter an email address, so we can verify the notice and you can ask for its removal.'
  if (f.rights_confirmed !== true) errors.rights_confirmed = 'Tick the box to confirm you have the rights to this text.'
  if (Object.keys(errors).length > 0) return { ok: false, errors }

  const service = {
    date: ISO_DATE.test(f.service_date) ? f.service_date : null,
    time: line(f.service_time),
    location_name: line(f.service_location_name),
    address: line(f.service_address),
    livestream_url: live || null,
  }
  const hasService = Object.values(service).some((v) => v !== null)
  return {
    ok: true,
    payload: {
      full_name: line(f.full_name) as string,
      birth_date: f.birth_date || null,
      death_date: f.death_date,
      city: line(f.city),
      state_code: f.state_code || null,
      obituary_text: text,
      service_details: hasService ? service : null,
      license_type: f.license_type,
      rights_confirmed: true,
      submitter_email: email,
      website: f.website || null,
    },
  }
}

export interface ObituarySubmitted {
  id: string
  status: 'pending_review'
}

export async function submitObituary(payload: ObituaryPayload): Promise<ObituarySubmitted> {
  const res = await api.post<ObituarySubmitted>('/obituaries/submit', payload)
  return res.data
}

/** A plain message for a failed submit: too many tries, a refused form, or the service being down. */
export function submitErrorMessage(status: number | undefined): string {
  if (status === 429) return 'Too many submissions from here just now. Please wait a minute and try again.'
  if (status === 422) return 'Some of the details could not be accepted. Check the dates, the state and the email, and try again.'
  return 'The notice could not be sent right now. Please try again in a few minutes.'
}
