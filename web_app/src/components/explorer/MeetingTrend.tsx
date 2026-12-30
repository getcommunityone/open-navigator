import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import { MIN_RECORDED, MIN_TOPIC, pct } from '../../utils/meetingMeasures'
import ChartFrame from '../chart/ChartFrame'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'

interface Timeline {
  years: { year: string; meetings: number; all_recorded_meetings: number; share: number }[]
}

const W = 640
const H = 120
const PAD = 24
const LINE = '#0f766e'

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
  return { years, isLoading: q.isLoading, isError: q.isError }
}

/** The same trend as a chart under the map. */
export default function MeetingTrend({ topic, stateCode, place, note }: { topic: string; stateCode: string | null; place: string; note?: string }) {
  const { years, isLoading, isError } = useMeetingYears(topic, stateCode)
  const max = Math.max(0, ...years.map((y) => y.share))
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / Math.max(1, years.length - 1)
  const y = (v: number) => H - PAD - (v / (max || 1)) * (H - 2 * PAD)
  const first = years[0]
  const last = years[years.length - 1]
  const title =
    years.length > 1
      ? `${place}: came up in ${pct(first!.share * 100)} of recorded meetings in ${first!.year}, ${pct(last!.share * 100)} in ${last!.year}`
      : `Share of recorded meetings where it came up, ${place}`
  return (
    <ChartFrame
      titleAs="h3"
      className="rounded-xl border border-slate-200 bg-white p-4"
      title={title}
      caption={`By year. Years with too little on record are left out.${note ? ` ${note}` : ''}`}
      legend={[{ key: 'share', label: 'Share of recorded meetings where it came up', color: LINE, shape: 'line' }]}
    >
      {isError ? (
        <LoadError what="the trend" />
      ) : isLoading ? (
        <p className="text-sm text-slate-500">
          <InlineSkeleton width="20ch" />
        </p>
      ) : years.length < 2 ? (
        <p className="text-sm text-slate-500">Not enough years on record to show a trend.</p>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="block w-full max-w-3xl" role="img" aria-label={years.map((d) => `${d.year}: ${pct(d.share * 100)}`).join(', ')}>
          <polyline fill="none" stroke={LINE} strokeWidth={2} points={years.map((d, i) => `${x(i)},${y(d.share)}`).join(' ')} />
          {years.map((d, i) => (
            <g key={d.year}>
              <circle cx={x(i)} cy={y(d.share)} r={3} fill={LINE} />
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
    </ChartFrame>
  )
}
