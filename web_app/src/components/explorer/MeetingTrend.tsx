import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import { MIN_RECORDED, MIN_TOPIC, pct } from '../../utils/meetingMeasures'
import InlineSkeleton from '../loading/InlineSkeleton'

interface Timeline {
  years: { year: string; meetings: number; all_recorded_meetings: number; share: number }[]
}

const W = 640
const H = 120
const PAD = 24

/** The topic's share of recorded meetings by year (the last ten with enough on record), for the country or one state. */
export function useMeetingYears(topic: string, stateCode: string | null, enabled = true) {
  const q = useQuery({
    queryKey: ['meeting-topic-timeline', topic, stateCode ?? ''],
    queryFn: async () => (await api.get<Timeline>(`/topics/${topic}/timeline`, { params: stateCode ? { state: stateCode } : {} })).data,
    enabled,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const years = (q.data?.years ?? []).filter((y) => y.all_recorded_meetings >= MIN_RECORDED && y.meetings >= MIN_TOPIC).slice(-10)
  return { years, isLoading: q.isLoading }
}

/** The same trend as a chart under the map. */
export default function MeetingTrend({ topic, stateCode, place }: { topic: string; stateCode: string | null; place: string }) {
  const { years, isLoading } = useMeetingYears(topic, stateCode)
  const max = Math.max(0, ...years.map((y) => y.share))
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / Math.max(1, years.length - 1)
  const y = (v: number) => H - PAD - (v / (max || 1)) * (H - 2 * PAD)
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-3" aria-label="Trend by year">
      <h3 className="text-sm font-semibold text-slate-900">Share of recorded meetings where it came up, {place}</h3>
      {isLoading ? (
        <p className="text-sm text-slate-500">
          <InlineSkeleton width="20ch" />
        </p>
      ) : years.length < 2 ? (
        <p className="text-sm text-slate-500">Not enough years on record to show a trend.</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="block w-full max-w-3xl" role="img" aria-label={years.map((d) => `${d.year}: ${pct(d.share * 100)}`).join(', ')}>
          <polyline fill="none" stroke="#1d4ed8" strokeWidth={2} points={years.map((d, i) => `${x(i)},${y(d.share)}`).join(' ')} />
          {years.map((d, i) => (
            <g key={d.year}>
              <circle cx={x(i)} cy={y(d.share)} r={3} fill="#1d4ed8" />
              <text x={x(i)} y={y(d.share) - 8} textAnchor="middle" fontSize={11} fill="#0f172a">
                {pct(d.share * 100)}
              </text>
              <text x={x(i)} y={H - 6} textAnchor="middle" fontSize={11} fill="#475569">
                {d.year}
              </text>
            </g>
          ))}
        </svg>
      )}
    </section>
  )
}
