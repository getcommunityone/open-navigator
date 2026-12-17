// #244 (CORE-4.1), #4312: type an address or a ZIP, or use the device's location, and learn whether the city, the town or
// the county governs it. An address or a point goes only in the body of `POST /api/governing-body` (Census boundaries), when
// the reader asks: not while they type, not in a link, not in analytics, not in storage. The box is emptied once it's answered.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { LockClosedIcon, MapPinIcon } from '@heroicons/react/24/outline'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import ZipSplitQuestions from '../components/ZipSplitQuestions'
import { describeGoverningBody, describeZip, pointToSend, type GoverningBodyAnswer, type GoverningBodyResponse } from '../utils/governingBody'
import { typedZip } from '../utils/findMyTown'
import { fetchZipLookup, type ZipLookup } from '../utils/zipLookup'

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'done'; data: GoverningBodyResponse; unmatched: string }
  | { kind: 'zip'; lookup: ZipLookup; picked: string | null }
  | { kind: 'error'; message: string }

export const UNMATCHED = "We couldn't match that address. Check the street number, the city and the ZIP code."
export const UNMATCHED_POINT = "We couldn't tell which city or county you are in. Type your street address instead."
export const UNAVAILABLE = 'The address lookup is unavailable right now. Please try again in a few minutes.'
export const ZIP_UNAVAILABLE = "We can't look up ZIP codes right now. Type your street address instead."
export const ZIP_UNKNOWN = "We don't have that ZIP code. Check it, or type your street address."
export const LOCATION_ROUGH = 'Your device only knows roughly where you are, which could be across the city limits. Type your street address instead.'
export const LOCATION_FAILED = "We couldn't get your location. Type your street address instead."

const buttonStyle = 'min-h-[44px] rounded-xl px-6 text-base font-bold'

function Answer({ answer, note, source }: { answer: GoverningBodyAnswer; note?: string; source: string }) {
  return (
    <div className="card space-y-2" role="status" data-answer>
      <h2 className="text-xl font-semibold text-gray-900">
        {answer.href ? (
          <Link to={answer.href} className="underline underline-offset-4">
            {answer.headline}
          </Link>
        ) : (
          answer.headline
        )}
      </h2>
      <p className="text-gray-700">{answer.why}</p>
      {answer.countyLine && (
        <p className="text-gray-700">
          {answer.countyHref ? (
            <Link to={answer.countyHref} className="underline underline-offset-4">
              {answer.countyLine}
            </Link>
          ) : (
            answer.countyLine
          )}
        </p>
      )}
      {note && <p className="text-sm text-gray-600">{note}</p>}
      <p className="text-sm text-gray-600">Boundaries: {source}</p>
    </div>
  )
}

export function WhoGovernsResult({ data, unmatched = UNMATCHED }: { data: GoverningBodyResponse; unmatched?: string }) {
  const answer = describeGoverningBody(data)
  if (!answer) {
    return (
      <p className="text-gray-700" role="status" data-unmatched>
        {unmatched}
      </p>
    )
  }
  return (
    <Answer answer={answer} note={data.matched_address ? `Matched as: ${data.matched_address}. We haven't stored it.` : undefined} source={data.source} />
  )
}

/** A ZIP's answer, or the one question about which side of the city limits the home is on. */
export function ZipResult({ lookup, picked, onPick }: { lookup: ZipLookup; picked: string | null; onPick: (id: string) => void }) {
  const question = lookup.questions.find((q) => q.layer === 'place')
  const choice = question?.choices.find((c) => c.jurisdiction_id === picked) ?? null
  const answer = question && !choice ? null : describeZip(lookup, choice)
  return (
    <div className="space-y-4">
      {question && (
        <ZipSplitQuestions zip={lookup.zip} questions={[question]} answers={picked ? { place: picked } : {}} onAnswer={(_layer, id) => onPick(id)} />
      )}
      {answer && <Answer answer={answer} source="U.S. Census Bureau, 2020" />}
      {!question && !answer && (
        <p className="text-gray-700" role="status" data-unmatched>
          {ZIP_UNKNOWN}
        </p>
      )}
    </div>
  )
}

export default function WhoGovernsPage() {
  const [address, setAddress] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })
  const loading = state.kind === 'loading'
  const ready = address.trim().length >= 5 && !loading

  const ask = async (body: { address: string } | { latitude: number; longitude: number }) => {
    try {
      const res = await withSpan('who_governs.lookup', () => api.post<GoverningBodyResponse>('/governing-body', body))
      setState({ kind: 'done', data: res.data, unmatched: 'address' in body ? UNMATCHED : UNMATCHED_POINT })
      // Answered, so the address has done its job. An address with no match stays, for the reader to correct.
      if (res.data.governing) setAddress('')
    } catch {
      setState({ kind: 'error', message: UNAVAILABLE })
    }
  }

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!ready) return
    setState({ kind: 'loading' })
    const zip = typedZip(address)
    if (!zip) return ask({ address: address.trim() })
    try {
      const lookup = await fetchZipLookup(zip)
      setState(lookup.available ? { kind: 'zip', lookup, picked: null } : { kind: 'error', message: ZIP_UNAVAILABLE })
    } catch {
      setState({ kind: 'error', message: ZIP_UNAVAILABLE })
    }
  }

  const useMyLocation = () => {
    if (loading) return
    if (!navigator.geolocation) return setState({ kind: 'error', message: LOCATION_FAILED })
    setState({ kind: 'loading' })
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const point = pointToSend(position.coords)
        if (point) void ask(point)
        else setState({ kind: 'error', message: LOCATION_ROUGH })
      },
      () => setState({ kind: 'error', message: LOCATION_FAILED }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    )
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Who governs my address?</h1>
        <p className="mt-1 text-gray-700">Find out whether your city, your town or your county makes the local decisions where you live.</p>
      </div>
      <div id="who-governs-privacy" className="flex gap-3 rounded-lg border border-teal-700 bg-teal-50 p-4 text-gray-900" data-testid="address-privacy">
        <LockClosedIcon className="mt-0.5 h-6 w-6 shrink-0 text-teal-800" aria-hidden="true" />
        <div>
          <p className="text-lg font-bold">We don’t store your address.</p>
          <p className="mt-1">
            We send it to the U.S. Census Bureau to find your city or county, show you the answer, and forget it. It isn’t saved to your
            account, our database or our logs. The same goes for your location. A ZIP code isn’t sent to the Census Bureau or stored.
          </p>
        </div>
      </div>
      <form onSubmit={onSubmit} className="space-y-3" autoComplete="off">
        <label htmlFor="who-governs-address" className="block font-medium text-gray-900">
          Street address or ZIP code
        </label>
        <div className="flex flex-col gap-3 sm:flex-row">
          {/* No autofill memory, and no spelling check, which some browsers run by sending the text away. */}
          <input
            id="who-governs-address"
            type="text"
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Street, city, state and ZIP"
            aria-describedby="who-governs-privacy"
            maxLength={200}
            className="min-h-[44px] w-full flex-1 rounded-md border border-gray-400 bg-white px-3 text-base text-gray-900"
          />
          <button type="submit" disabled={!ready} className={`${buttonStyle} bg-[#0f766e] text-white hover:bg-[#115e59] disabled:bg-gray-600`}>
            {loading ? 'Looking up…' : 'Look up'}
          </button>
        </div>
        <button
          type="button"
          onClick={useMyLocation}
          disabled={loading}
          className="inline-flex min-h-[44px] items-center gap-2 font-semibold text-teal-800 underline underline-offset-4 disabled:text-gray-600"
        >
          <MapPinIcon className="h-5 w-5" aria-hidden="true" />
          Use my location instead
        </button>
      </form>
      {state.kind === 'done' && <WhoGovernsResult data={state.data} unmatched={state.unmatched} />}
      {state.kind === 'zip' && <ZipResult lookup={state.lookup} picked={state.picked} onPick={(id) => setState({ ...state, picked: id })} />}
      {state.kind === 'error' && (
        <p className="text-gray-700" role="alert">
          {state.message}
        </p>
      )}
    </div>
  )
}
