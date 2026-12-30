import { useState } from 'react'
import { MARK_STYLE, SITE_STYLE, markPath, siteMark, type MapSite } from '../stance/siteMarkers'
import { SHOWN_AT_FIRST } from './RankedPlaces'

type Site = MapSite & { status: keyof typeof SITE_STYLE }

/** "Tuscaloosa · planned": the town, and for a data center what stage it is at. */
function under(s: Site): string {
  const stage = s.status === 'shelter' || s.status === 'job_center' ? null : SITE_STYLE[s.status].words
  return [s.city, stage].filter(Boolean).join(' · ')
}

/** The places in the area the map shows, beside it (#5638). Pressing one opens it on the map, on its streets. */
export default function SiteList({ title, sites, many, current, onPick }: { title: string; sites: readonly Site[]; many: string; current: string | null; onPick: (s: Site) => void }) {
  const [all, setAll] = useState(false)
  const rows = all ? sites : sites.slice(0, SHOWN_AT_FIRST)
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4" data-testid="site-list">
      <h2 className="!font-sans text-[15px] font-semibold leading-snug text-slate-900">{title}</h2>
      {sites.length === 0 ? (
        <p className="mt-1 text-[15px] text-slate-700">No {many} are mapped here.</p>
      ) : (
        <ol className="m-0 mt-2 list-none divide-y divide-slate-200 border-y border-slate-200 p-0">
          {rows.map((s) => {
            const st = MARK_STYLE[siteMark(s)]
            const sub = under(s)
            return (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => onPick(s)}
                  aria-current={s.id === current ? 'true' : undefined}
                  className={`flex min-h-11 w-full items-center gap-2.5 py-1.5 text-left hover:bg-teal-50 ${s.id === current ? 'bg-teal-50' : ''}`}
                >
                  <svg viewBox="-10 -10 20 20" className="h-5 w-5 shrink-0" aria-hidden>
                    <path d={markPath(st.shape, 0, 0, 7)} fill={st.fill} stroke={st.stroke} strokeWidth={2} strokeLinejoin="round" />
                  </svg>
                  <span className="min-w-0">
                    <span className="block text-[15px] font-semibold leading-tight text-slate-900">{s.name}</span>
                    {sub ? <span className="block text-[13px] leading-snug text-slate-600">{sub}</span> : null}
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      )}
      {sites.length > SHOWN_AT_FIRST ? (
        <button type="button" onClick={() => setAll((v) => !v)} aria-expanded={all} className="mt-1 min-h-11 text-[15px] font-semibold text-teal-800 hover:underline">
          {all ? 'Show fewer' : `Show all ${sites.length.toLocaleString('en-US')}`}
        </button>
      ) : null}
    </section>
  )
}
