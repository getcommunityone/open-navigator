/**
 * The signed-in reader's number for text alerts (#3783): `GET`, `PUT`, `DELETE /me/phone` and `POST /me/phone/confirm`
 * (`api/routes/phone.py`). The number is sent once, when the reader types it; the server answers with its last two
 * digits only, and nothing here stores, logs or tracks the number or the code (AGENTS.md "Our users' data").
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Texts").
 */
import api from './api'

export interface PhoneState {
  has_phone: boolean
  confirmed: boolean
  last_digits: string | null
  /** True only when the API can really send a text (TEXT_TRANSPORT=twilio). */
  can_text: boolean
}

/** The version of the consent wording in `TextAlertsPanel`. Change it whenever that wording changes. */
export const TEXT_CONSENT_VERSION = '2026-12-17'

export const phoneKey = ['me', 'phone'] as const

export async function fetchPhone(): Promise<PhoneState> {
  return (await api.get<PhoneState>('/me/phone')).data
}

export async function putPhone(phone: string): Promise<{ confirmed: boolean; code_sent: boolean }> {
  return (await api.put('/me/phone', { phone, consent_version: TEXT_CONSENT_VERSION })).data
}

export async function confirmPhone(code: string): Promise<{ confirmed: boolean }> {
  return (await api.post('/me/phone/confirm', { code })).data
}

export async function deletePhone(): Promise<void> {
  await api.delete('/me/phone')
}

interface HttpError {
  response?: { status?: number; data?: { attempts_left?: number; detail?: unknown } }
}

/** A plain-words message for a failed phone call, from its status. Never repeats the number or the code. */
export function phoneErrorMessage(err: unknown, step: 'number' | 'code' | 'remove'): string {
  const res = (err as HttpError | null)?.response
  const status = res?.status
  if (step === 'number') {
    if (status === 422) return 'Enter a US mobile number, like (205) 555-0100.'
    if (status === 409) return 'That number is already used by another account.'
    // The server's two 429 answers ("wait a minute", "too many today") are plain words with no number in them.
    if (status === 429) return typeof res?.data?.detail === 'string' ? res.data.detail : 'Too many codes. Please try again later.'
    if (status === 502) return "We couldn't send the text. Please try again."
  }
  if (step === 'code') {
    if (status === 400) {
      const left = res?.data?.attempts_left
      return typeof left === 'number' ? `That code didn't match. ${left} ${left === 1 ? 'try' : 'tries'} left.` : "That code didn't match."
    }
    if (status === 410) return 'That code has expired. Ask for a new one.'
    if (status === 404) return 'No number on file. Add it again.'
  }
  return "That didn't save. Please try again."
}
