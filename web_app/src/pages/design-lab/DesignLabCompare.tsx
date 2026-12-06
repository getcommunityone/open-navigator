// /design-lab (#2034): every model's final scores, recommendation and screenshots side by side.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CONCEPTS, MODELS, WIDTHS } from './registry'

interface Scores {
  model: string
  model_version?: string
  recommended?: string
  minutes?: number
  final?: Record<string, Record<string, number>>
  rounds?: unknown[]
}
const AXES = ['visual', 'usability', 'trust', 'discoverability', 'mobile', 'engagement']

export default function DesignLabCompare() {
  const [scores, setScores] = useState<Record<string, Scores | null>>({})
  const [width, setWidth] = useState<number>(1440)
  const [concept, setConcept] = useState<string>('stories')
  useEffect(() => {
    for (const m of MODELS)
      fetch(`/design-lab/${m}/scores.json`)
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null)
        .then((s) => setScores((prev) => ({ ...prev, [m]: s })))
  }, [])
  return (
    <main className="mx-auto max-w-[1600px] p-6 font-sans text-stone-900">
      <h1 className="font-display text-3xl">Design lab: four models, same brief</h1>
      <table className="mt-6 w-full border-collapse text-sm">
        <thead>
          <tr className="border-b text-left">
            <th className="py-2">Model</th>
            <th>Concept</th>
            {AXES.map((a) => (
              <th key={a}>{a}</th>
            ))}
            <th>Min</th>
            <th>Rounds</th>
            <th>Recommends</th>
          </tr>
        </thead>
        <tbody>
          {MODELS.flatMap((m) =>
            CONCEPTS.map((c) => {
              const s = scores[m]
              const row = s?.final?.[c]
              return (
                <tr key={`${m}-${c}`} className="border-b">
                  <td className="py-1 font-semibold">{c === 'search' ? `${m}${s?.model_version ? ` (${s.model_version})` : ''}` : ''}</td>
                  <td>
                    <Link className="text-teal-800 underline" to={`/design-lab/${m}/${c}`}>
                      {c}
                    </Link>
                  </td>
                  {AXES.map((a) => (
                    <td key={a} className={row?.[a] != null && row[a] >= 9 ? 'font-bold text-teal-800' : ''}>
                      {row?.[a] ?? '—'}
                    </td>
                  ))}
                  <td>{c === 'search' ? (s?.minutes ?? '—') : ''}</td>
                  <td>{c === 'search' ? (s?.rounds?.length ?? '—') : ''}</td>
                  <td>{c === 'search' ? (s?.recommended ?? (s === null ? 'no results yet' : '…')) : ''}</td>
                </tr>
              )
            }),
          )}
        </tbody>
      </table>
      <div className="mt-8 flex flex-wrap gap-4">
        <label>
          Concept{' '}
          <select className="border p-1" value={concept} onChange={(e) => setConcept(e.target.value)}>
            {CONCEPTS.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Width{' '}
          <select className="border p-1" value={width} onChange={(e) => setWidth(Number(e.target.value))}>
            {WIDTHS.map((w) => (
              <option key={w}>{w}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="mt-4 grid gap-4" style={{ gridTemplateColumns: `repeat(${MODELS.length}, minmax(0, 1fr))` }}>
        {MODELS.map((m) => (
          <figure key={m} className="m-0">
            <figcaption className="mb-2 font-semibold">{m}</figcaption>
            <img
              className="w-full border"
              src={`/design-lab/${m}/shots/${concept}-${width}.png`}
              alt={`${m}, ${concept} concept at ${width} pixels wide`}
              onError={(e) => (e.currentTarget.style.display = 'none')}
            />
          </figure>
        ))}
      </div>
    </main>
  )
}
