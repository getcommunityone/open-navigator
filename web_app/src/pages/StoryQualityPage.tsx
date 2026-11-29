// Screens a story left out because the record is missing or all one clear outcome (#1509).
// Readers never see these as tabs. This page is the quality report for the story and place in the URL.
import { useTopicStories } from '../hooks/useTopicStories'
import { useStoryQualityReport } from '../hooks/useStoryQualityReport'
import { STATE_CODES } from '../lib/usStates'
import { stateName } from '../utils/routeMeta'
import { useSearchParams } from 'react-router-dom'

const KIND_LABEL = { missing: 'Missing', uniform: 'All green' } as const

export default function StoryQualityPage() {
  const [sp, setSp] = useSearchParams()
  const storyId = sp.get('story') || 'data-centers'
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : undefined
  const city = stateCode ? sp.get('city')?.trim() || null : null
  const topics = useTopicStories()
  const report = useStoryQualityReport(storyId, stateCode, city)

  const set = (next: { story?: string; state?: string; city?: string | null }) => {
    const q = new URLSearchParams(sp)
    const story = next.story ?? storyId
    if (story && story !== 'data-centers') q.set('story', story)
    else q.delete('story')
    const state = next.state === undefined ? stateCode : next.state
    if (state) q.set('state', state)
    else q.delete('state')
    const place = next.city === undefined ? city : next.city
    if (place) q.set('city', place)
    else q.delete('city')
    setSp(q, { replace: true })
  }

  const options = topics.live.length > 0 ? topics.live : [{ id: 'data-centers', title: 'Data centers' }]

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-3">
      <header>
        <h2 className="text-lg font-semibold text-slate-900">
          Story quality · {report.title} · {report.placeLabel}
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Screens left out of the story because nothing is on record, or the record is all one clear outcome. A screen that is still loading, or whose request failed, stays in the story and is not listed here.
        </p>
      </header>
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => e.preventDefault()}>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
          Story
          <select
            className="rounded border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-900"
            value={options.some((o) => o.id === storyId) ? storyId : 'data-centers'}
            onChange={(e) => set({ story: e.target.value })}
          >
            {options.map((o) => (
              <option key={o.id} value={o.id}>
                {o.title}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
          Place
          <select
            className="rounded border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-900"
            value={stateCode ?? ''}
            onChange={(e) => set({ state: e.target.value, city: e.target.value ? city : null })}
          >
            <option value="">National</option>
            {STATE_CODES.map((code) => (
              <option key={code} value={code}>
                {stateName(code) ?? code}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
          City
          <input
            className="rounded border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-900"
            value={city ?? ''}
            disabled={!stateCode}
            placeholder={stateCode ? 'Optional' : 'Pick a state first'}
            onChange={(e) => set({ city: e.target.value.trim() ? e.target.value : null })}
          />
        </label>
      </form>
      {report.cityNote && <p className="text-sm text-slate-600">{report.cityNote}</p>}
      {report.unknown ? (
        <p className="text-sm text-slate-700">That story isn&apos;t available.</p>
      ) : report.pending ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Loading the record…
        </p>
      ) : report.rows.length === 0 ? (
        <p className="text-sm text-slate-700">Nothing was left out for this place.</p>
      ) : (
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">
            Screens left out of {report.title} for {report.placeLabel}
          </caption>
          <thead>
            <tr className="border-b border-slate-300 text-left text-slate-600">
              <th className="py-2 pr-3 font-medium">Screen</th>
              <th className="py-2 pr-3 font-medium">Left out</th>
              <th className="py-2 font-medium">Why</th>
            </tr>
          </thead>
          <tbody>
            {report.rows.map((row) => (
              <tr key={row.id} className="border-b border-slate-200 align-top">
                <th className="py-2 pr-3 text-left font-medium text-slate-900">{row.eyebrow}</th>
                <td className="py-2 pr-3 text-slate-700">{KIND_LABEL[row.kind]}</td>
                <td className="py-2 text-slate-800">{row.why}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
