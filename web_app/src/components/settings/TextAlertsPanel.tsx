/**
 * Settings → Following: text alerts (#3783). Off by default. Turning them on shows what the reader will get and how to
 * stop, asks for a US mobile number with the consent wording (`TEXT_CONSENT_VERSION`), and confirms the number with a
 * texted code before any alert can go out. Turning them off deletes the number at once, the same as replying STOP.
 *
 * Shown only from the server's state (`GET /me/phone`): nothing while it loads or if it can't be loaded, and nothing
 * at all while the API can't really text (`can_text` false) unless the reader already has a number, so no one waits
 * for a code that can't arrive. The number is typed once and cleared after it is sent; the page knows only its last
 * two digits. Nothing here logs or tracks the number or the code.
 * The public page `/text-alerts` (`pages/TextAlerts.tsx`, #4290) draws the same view, so a phone carrier's reviewer sees
 * the real steps without signing in.
 * Design: web_docs/docs/development/weekly-email-and-alerts-design.md ("Texts").
 */
import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import EmailSwitch from '../EmailSwitch'
import { docsUrl } from '../../utils/docsLinks'
import {
  confirmPhone,
  deletePhone,
  fetchPhone,
  phoneErrorMessage,
  phoneKey,
  putPhone,
  type PhoneState,
} from '../../lib/phone'

// eslint-disable-next-line react-refresh/only-export-components
export const TEXT_SWITCH_LABEL = 'Text alerts'
// eslint-disable-next-line react-refresh/only-export-components
export const WHAT_YOU_GET =
  'A text when something you follow with alerts on is on an official agenda or notice: one item, with its link. ' +
  'At most one text a day, between 9 a.m. and 8 p.m. where the place is.'
// eslint-disable-next-line react-refresh/only-export-components
export const HOW_TO_STOP =
  'Reply STOP to any text, or turn this off here. Either way your number is deleted at once. Reply HELP for help.'
// eslint-disable-next-line react-refresh/only-export-components
export const CONSENT_TEXT =
  'By choosing "Agree and text me a code", you agree to get automated texts from CommunityOne Navigator at this number: ' +
  'a code to confirm it, then alerts about public meetings and hearings on the topics and places you follow, up to one ' +
  'alert a day. Agreeing is not a condition of using the site. Message and data rates may apply. Reply STOP to stop, ' +
  'HELP for help. US numbers only.'

/** The exact wording a reader agrees to, with the links the carriers ask for. Change it: change `TEXT_CONSENT_VERSION`. */
export function TextConsent() {
  return (
    <>
      {CONSENT_TEXT} See our{' '}
      <a href={docsUrl('/legal/terms-of-service')} target="_blank" rel="noreferrer" className="underline">
        Terms of Service
      </a>{' '}
      and{' '}
      <a href={docsUrl('/legal/privacy-policy')} target="_blank" rel="noreferrer" className="underline">
        Privacy Policy
      </a>
      .
    </>
  )
}

export type TextStep = 'idle' | 'number' | 'code'
export type TextMode = 'hidden' | 'off' | 'enter-number' | 'enter-code' | 'on'

/** What the panel shows for the server's state and the reader's step. */
// eslint-disable-next-line react-refresh/only-export-components
export function textPanelMode(phone: PhoneState | null | undefined, step: TextStep): TextMode {
  if (!phone) return 'hidden'
  if (phone.has_phone && phone.confirmed) return 'on'
  if (!phone.can_text && !phone.has_phone) return 'hidden'
  if (step === 'number' && phone.can_text) return 'enter-number'
  if (phone.has_phone) return 'enter-code'
  return 'off'
}

export interface TextAlertsViewProps {
  mode: TextMode
  lastDigits: string | null
  /** False while the API can't really text: "Send a new code" is then not offered. */
  canText?: boolean
  busy: boolean
  error: string | null
  /** Starts every element id, so a page can draw the view more than once. */
  idPrefix?: string
  onTurnOn: () => void
  onTurnOff: () => void
  onSendNumber: (phone: string) => void
  onConfirm: (code: string) => void
  onNewCode: () => void
  onCancel: () => void
}

export function TextAlertsView({
  mode,
  lastDigits,
  canText = true,
  busy,
  error,
  idPrefix = 'text-alerts',
  onTurnOn,
  onTurnOff,
  onSendNumber,
  onConfirm,
  onNewCode,
  onCancel,
}: TextAlertsViewProps) {
  const [number, setNumber] = useState('')
  const [code, setCode] = useState('')
  if (mode === 'hidden') return null
  const ending = lastDigits ? ` ending ${lastDigits}` : ''
  const errorLine = error ? (
    <p role="alert" className="mt-2 text-sm text-red-700">
      {error}
    </p>
  ) : null

  const sendNumber = (e: FormEvent) => {
    e.preventDefault()
    if (busy || !number.trim()) return
    onSendNumber(number)
    setNumber('')
  }
  const sendCode = (e: FormEvent) => {
    e.preventDefault()
    if (busy || !code.trim()) return
    onConfirm(code.trim())
    setCode('')
  }

  return (
    <section className="mb-6 rounded-lg border border-gray-200 p-4" aria-labelledby={`${idPrefix}-heading`} data-testid="text-alerts">
      <h3 id={`${idPrefix}-heading`} className="text-sm font-semibold text-gray-900 mb-3">
        Texts
      </h3>
      {mode === 'off' || mode === 'on' ? (
        <EmailSwitch
          label={TEXT_SWITCH_LABEL}
          on={mode === 'on'}
          busy={busy}
          error={false}
          onChange={(on) => (on ? onTurnOn() : onTurnOff())}
          testId="text-alerts-switch"
        />
      ) : null}
      {mode === 'on' && (
        <p className="mt-2 text-sm text-gray-700" data-testid="text-alerts-on">
          Texts go to {ending ? `the number${ending}` : 'your number'}. {WHAT_YOU_GET}
        </p>
      )}
      {mode !== 'on' && <p className="mt-2 text-sm text-gray-700">{WHAT_YOU_GET}</p>}
      <p className="mt-1 text-sm text-gray-600">{HOW_TO_STOP}</p>

      {mode === 'enter-number' && (
        <form className="mt-3 flex flex-col gap-2" onSubmit={sendNumber} data-testid="text-alerts-number">
          <label htmlFor={`${idPrefix}-phone`} className="text-sm font-medium text-gray-700">
            Mobile number
          </label>
          <input
            id={`${idPrefix}-phone`}
            type="tel"
            inputMode="tel"
            autoComplete="tel-national"
            value={number}
            onChange={(e) => setNumber(e.target.value)}
            className="block w-full max-w-xs rounded-md border border-gray-400 px-3 py-2 text-gray-900 shadow-sm"
            placeholder="(205) 555-0100"
          />
          <p className="text-xs text-gray-600" data-testid="text-alerts-consent">
            <TextConsent />
          </p>
          <div className="flex gap-2">
            <button type="submit" aria-disabled={busy} className="rounded-md bg-[#354F52] px-3 py-1.5 text-sm text-white aria-disabled:opacity-50">
              Agree and text me a code
            </button>
            <button type="button" onClick={onCancel} className="rounded-md border border-gray-300 px-3 py-1.5 text-sm text-gray-800">
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === 'enter-code' && (
        <form className="mt-3 flex flex-col gap-2" onSubmit={sendCode} data-testid="text-alerts-code">
          <label htmlFor={`${idPrefix}-code-input`} className="text-sm font-medium text-gray-700">
            Enter the 6-digit code we texted to {ending ? `the number${ending}` : 'your number'}
          </label>
          <input
            id={`${idPrefix}-code-input`}
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            className="block w-32 rounded-md border border-gray-400 px-3 py-2 text-gray-900 shadow-sm"
          />
          <p className="text-xs text-gray-600">No alert is texted until the number is confirmed.</p>
          <div className="flex flex-wrap gap-2">
            <button type="submit" aria-disabled={busy} className="rounded-md bg-[#354F52] px-3 py-1.5 text-sm text-white aria-disabled:opacity-50">
              Confirm
            </button>
            {canText && (
              <button type="button" onClick={onNewCode} className="rounded-md border border-gray-300 px-3 py-1.5 text-sm text-gray-800">
                Send a new code
              </button>
            )}
            <button type="button" onClick={onTurnOff} aria-disabled={busy} className="px-3 py-1.5 text-sm text-gray-700 underline">
              Remove this number
            </button>
          </div>
        </form>
      )}
      {errorLine}
    </section>
  )
}

export default function TextAlertsPanel() {
  const qc = useQueryClient()
  const [step, setStep] = useState<TextStep>('idle')
  const [error, setError] = useState<string | null>(null)
  const q = useQuery({ queryKey: phoneKey, queryFn: fetchPhone, retry: false, staleTime: 30_000 })
  const refresh = () => qc.invalidateQueries({ queryKey: phoneKey })

  const sendNumber = useMutation({
    mutationFn: putPhone,
    onSuccess: () => {
      setError(null)
      setStep('code')
      // Show the code step at once (an unconfirmed number on file), then take the server's own state.
      qc.setQueryData<PhoneState>(phoneKey, (old) => ({
        has_phone: true,
        confirmed: false,
        last_digits: old?.has_phone ? old.last_digits : null,
        can_text: old?.can_text ?? true,
      }))
      refresh()
    },
    onError: (e) => setError(phoneErrorMessage(e, 'number')),
  })
  const confirm = useMutation({
    mutationFn: confirmPhone,
    onSuccess: () => {
      setError(null)
      setStep('idle')
      refresh()
    },
    onError: (e) => setError(phoneErrorMessage(e, 'code')),
  })
  const remove = useMutation({
    mutationFn: deletePhone,
    onSuccess: () => {
      setError(null)
      setStep('idle')
      qc.setQueryData<PhoneState>(phoneKey, (old) => ({
        has_phone: false,
        confirmed: false,
        last_digits: null,
        can_text: old?.can_text ?? false,
      }))
    },
    onError: (e) => setError(phoneErrorMessage(e, 'remove')),
  })
  const busy = sendNumber.isPending || confirm.isPending || remove.isPending

  return (
    <TextAlertsView
      mode={textPanelMode(q.data, step)}
      lastDigits={q.data?.last_digits ?? null}
      canText={q.data?.can_text ?? false}
      busy={busy}
      error={error}
      onTurnOn={() => {
        setError(null)
        setStep('number')
      }}
      onTurnOff={() => {
        if (!busy) remove.mutate()
      }}
      onSendNumber={(phone) => sendNumber.mutate(phone)}
      onConfirm={(code) => confirm.mutate(code)}
      onNewCode={() => {
        setError(null)
        setStep('number')
      }}
      onCancel={() => {
        setError(null)
        setStep('idle')
      }}
    />
  )
}
