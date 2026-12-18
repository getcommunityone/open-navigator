// #244 (CORE-4.1), #4312: type a ZIP, or use the device's location, and learn whether the city, the town or the county
// governs there. Never a street address (owner, #4340): a ZIP split by the city limits is settled by the reader's pick. A
// point goes only in the body of `POST /api/governing-body` (Census boundaries): not in a link, analytics or storage.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { MapPinIcon } from '@heroicons/react/24/outline'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import ZipSplitQuestions from '../components/ZipSplitQuestions'
import { askDevicePoint, LOCATION_FAILED, LOCATION_ROUGH } from '../utils/devicePoint'
import { describeGoverningBody, describeZip, type GoverningBodyAnswer, type GoverningBodyResponse } from '../utils/governingBody'
import { fetchZipLookup, type ZipLookup } from '../utils/zipLookup'

type State =
  | { kind: 'idle' }
  | { kind: 'loading'; via: 'location' | 'zip' }
  | { kind: 'done'; data: GoverningBodyResponse }
  | { kind: 'zip'; lookup: ZipLookup; picked: string | null }
  | { kind: 'error'; message: string }

export const UNMATCHED = "We couldn't tell which city or county you are in. Use your ZIP code instead."
export const UNAVAILABLE = 'The lookup is unavailable right now. Please try again in a few minutes.'
export const ZIP_UNAVAILABLE = "We can't look up ZIP codes right now. Use your location instead."
export const ZIP_UNKNOWN = "We don't have that ZIP code. Check it, or use your location."

const buttonStyle = 'min-h-[44px] rounded-xl px-6 text-base font-bold'

function Answer({ answer, source }: { answer: GoverningBodyAnswer; source: string }) {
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
      <p className="text-sm text-gray-600">Boundaries: {source}</p>
    </div>
  )
}

export function WhoGovernsResult({ data }: { data: GoverningBodyResponse }) {
  const answer = describeGoverningBody(data)
  if (!answer) {
    return (
      <p className="text-gray-700" role="status" data-unmatched>
        {UNMATCHED}
      </p>
    )
  }
  return <Answer answer={answer} source={data.source} />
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
      {question && !picked && <p className="text-gray-700">Not sure which side you are on? Use your location when you are at home.</p>}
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
  const [zip, setZip] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })
  const loading = state.kind === 'loading'
  const ready = zip.length === 5 && !loading

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!ready) return
    setState({ kind: 'loading', via: 'zip' })
    try {
      const lookup = await fetchZipLookup(zip)
      setState(lookup.available ? { kind: 'zip', lookup, picked: null } : { kind: 'error', message: ZIP_UNAVAILABLE })
    } catch {
      setState({ kind: 'error', message: ZIP_UNAVAILABLE })
    }
  }

  const answerMyLocation = async () => {
    if (loading) return
    setState({ kind: 'loading', via: 'location' })
    const point = await askDevicePoint()
    if (typeof point === 'string') return setState({ kind: 'error', message: point === 'rough' ? LOCATION_ROUGH : LOCATION_FAILED })
    try {
      const res = await withSpan('who_governs.lookup', () => api.post<GoverningBodyResponse>('/governing-body', point))
      setState({ kind: 'done', data: res.data })
    } catch {
      setState({ kind: 'error', message: UNAVAILABLE })
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Who governs where I live?</h1>
        <p className="mt-1 text-gray-700">Find out whether your city, your town or your county makes the local decisions where you live.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-3">
        <button
          type="button"
          onClick={() => void answerMyLocation()}
          disabled={loading}
          aria-describedby="who-governs-privacy"
          className={`${buttonStyle} inline-flex items-center gap-2 bg-[#0f766e] text-white hover:bg-[#115e59] disabled:bg-gray-600`}
        >
          <MapPinIcon className="h-5 w-5" aria-hidden="true" />
          {state.kind === 'loading' && state.via === 'location' ? 'Looking up…' : 'Use my location'}
        </button>
        <label htmlFor="who-governs-zip" className="block font-medium text-gray-900">
          Or enter your ZIP code
        </label>
        <div className="flex gap-3">
          <input
            id="who-governs-zip"
            type="text"
            inputMode="numeric"
            autoComplete="postal-code"
            value={zip}
            onChange={(e) => setZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
            aria-describedby="who-governs-privacy"
            className="min-h-[44px] w-32 rounded-md border border-gray-500 bg-white px-3 text-base text-gray-900"
          />
          <button
            type="submit"
            disabled={!ready}
            className={`${buttonStyle} border-2 border-teal-800 bg-white text-teal-800 hover:bg-teal-50 disabled:border-gray-400 disabled:text-gray-600`}
          >
            {state.kind === 'loading' && state.via === 'zip' ? 'Looking up…' : 'Look up'}
          </button>
        </div>
        <p id="who-governs-privacy" className="text-sm text-gray-700" data-testid="location-privacy">
          No street address needed. Your location goes to the U.S. Census Bureau for this one answer. We don’t store it.
        </p>
      </form>
      <p className="text-sm text-gray-700">
        Looking for food, shelter or health care nearby?{' '}
        <Link to="/near-home" className="font-semibold text-teal-800 underline">
          What’s near my home
        </Link>
      </p>
      {state.kind === 'done' && <WhoGovernsResult data={state.data} />}
      {state.kind === 'zip' && <ZipResult lookup={state.lookup} picked={state.picked} onPick={(id) => setState({ ...state, picked: id })} />}
      {state.kind === 'error' && (
        <p className="text-gray-700" role="alert">
          {state.message}
        </p>
      )}
    </div>
  )
}
