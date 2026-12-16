// #854: a decision's own public comment, as one diverging bar (Against left, For right), on the decision page.
// Every figure is the API's own count (`GET /api/decision-stance/{id}`, from `decision_public_stance`); nothing is
// estimated. A decision with no public-comment row says "No public comment recorded" instead of an empty bar, and an
// unpublished mart or a failed load says so rather than claim nothing was said.
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import ChartFrame from './chart/ChartFrame'
import DivergingBars from './matrix/DivergingBars'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import { stanceTitle, stanceTitleSupport } from '../pages/DecisionStancePage'
import { NO_PUBLIC_COMMENT, STANCE_BAR_LEGEND, stanceBars, type DecisionStanceItem } from '../utils/decisionStanceBars'

export interface DecisionStanceOneResponse {
  available: boolean
  item: DecisionStanceItem | null
}

interface ViewProps {
  data?: DecisionStanceOneResponse
  isLoading?: boolean
  isError?: boolean
  /** The decision's place in plain words ("Testville, Alabama"), for the takeaway title. */
  place?: string
  stateCode?: string | null
}

/** The block's body for a given answer; split out so it renders in tests without a network. */
export function DecisionPublicCommentView({ data, isLoading, isError, place, stateCode }: ViewProps) {
  if (isLoading) return null
  const shell = (body: ReactNode) => (
    <section className="mb-6 rounded-xl border border-gray-200 bg-white p-5" data-decision-public-comment>
      <h2 className="mb-3 text-lg font-semibold text-gray-900">Public comment</h2>
      {body}
    </section>
  )
  if (isError) {
    return shell(
      <p className="text-sm text-gray-700" role="status">
        Public comment for this decision can't be loaded right now.
      </p>,
    )
  }
  if (!data || !data.available) {
    return shell(
      <p className="text-sm text-gray-700" role="status" data-unavailable>
        Public comment by decision isn't published yet.
      </p>,
    )
  }
  const { rows, maxSide } = stanceBars(data.item ? [data.item] : [])
  if (!data.item || rows.length === 0) {
    return shell(
      <p className="text-sm text-gray-700" role="status" data-no-public-comment>
        {NO_PUBLIC_COMMENT}.
      </p>,
    )
  }
  const more = stateCode ? `/decision-stance?state=${encodeURIComponent(stateCode)}` : '/decision-stance'
  return shell(
    <>
      <ChartFrame
        title={stanceTitle([data.item], place || 'This decision')}
        titleAs="h3"
        titleSupport={stanceTitleSupport([data.item], 1)}
        caption="Speakers against to the left, for to the right, from the meeting record."
        legend={STANCE_BAR_LEGEND.map((l) => ({ key: l.key, label: l.label, color: l.color }))}
      >
        <DivergingBars rows={rows} maxSide={maxSide} revealed hot={null} axisLabel="Against ← → For" hotKeyOf={(s) => s.key} />
      </ChartFrame>
      <p className="mt-3 text-sm">
        <Link to={more} className="text-[#1a6b6b] underline">
          Public comment on other decisions
        </Link>
      </p>
    </>,
  )
}

export default function DecisionPublicComment({ id, place, stateCode }: { id: string; place?: string; stateCode?: string | null }) {
  const { data, isLoading, isError } = useQuery<DecisionStanceOneResponse>({
    queryKey: ['decision-stance-one', id],
    queryFn: () =>
      withSpan('decision_stance.fetch_one', async () => {
        const res = await api.get(`/decision-stance/${encodeURIComponent(id)}`)
        return res.data as DecisionStanceOneResponse
      }),
    enabled: !!id,
  })
  return <DecisionPublicCommentView data={data} isLoading={isLoading} isError={isError} place={place} stateCode={stateCode} />
}
