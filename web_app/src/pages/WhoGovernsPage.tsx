// #244 (CORE-4.1): type an address, learn whether the city, the town or the county governs it. The address goes only to
// the lookup (`GET /api/governing-body`, Census boundaries); it is not put in the URL and we don't store it.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import { describeGoverningBody, type GoverningBodyResponse } from '../utils/governingBody'

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'done'; data: GoverningBodyResponse }
  | { kind: 'error'; message: string }

export const UNMATCHED = "We couldn't match that address. Check the street number, the city and the ZIP code."
export const UNAVAILABLE = 'The address lookup is unavailable right now. Please try again in a few minutes.'

export function WhoGovernsResult({ data }: { data: GoverningBodyResponse }) {
  const answer = describeGoverningBody(data)
  if (!answer) {
    return (
      <p className="text-sm text-gray-700" role="status" data-unmatched>
        {UNMATCHED}
      </p>
    )
  }
  return (
    <div className="card space-y-2" role="status" data-answer>
      <h2 className="text-lg font-semibold text-gray-900">
        {answer.href ? <Link to={answer.href}>{answer.headline}</Link> : answer.headline}
      </h2>
      <p className="text-sm text-gray-700">{answer.why}</p>
      {answer.countyLine && (
        <p className="text-sm text-gray-700">
          {answer.countyHref ? <Link to={answer.countyHref}>{answer.countyLine}</Link> : answer.countyLine}
        </p>
      )}
      {data.matched_address && <p className="text-xs text-gray-500">Matched as: {data.matched_address}</p>}
      <p className="text-xs text-gray-500">Boundaries: {data.source}</p>
    </div>
  )
}

export default function WhoGovernsPage() {
  const [address, setAddress] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    const a = address.trim()
    if (a.length < 5) return
    setState({ kind: 'loading' })
    try {
      const res = await withSpan('who_governs.lookup', () => api.get('/governing-body', { params: { address: a } }))
      setState({ kind: 'done', data: res.data as GoverningBodyResponse })
    } catch {
      setState({ kind: 'error', message: UNAVAILABLE })
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Who governs my address?</h1>
        <p className="mt-1 text-sm text-gray-600">
          Find out whether your city, your town or your county makes the local decisions where you live.
        </p>
      </div>
      <form onSubmit={onSubmit} className="card flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="who-governs-address" className="mb-2 block text-sm font-medium text-gray-700">
            Street address
          </label>
          <input
            id="who-governs-address"
            type="text"
            autoComplete="street-address"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Street, city, state and ZIP"
            maxLength={200}
            className="block w-full rounded-md border-gray-300 text-gray-900 shadow-sm"
          />
        </div>
        <button
          type="submit"
          disabled={address.trim().length < 5 || state.kind === 'loading'}
          className="rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {state.kind === 'loading' ? 'Looking up…' : 'Look up'}
        </button>
      </form>
      <p className="text-xs text-gray-500">We use the address only for this lookup and don't keep it.</p>
      {state.kind === 'done' && <WhoGovernsResult data={state.data} />}
      {state.kind === 'error' && (
        <p className="text-sm text-gray-700" role="status">
          {state.message}
        </p>
      )}
    </div>
  )
}
