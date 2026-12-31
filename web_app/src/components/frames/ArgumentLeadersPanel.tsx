// Expandable drill-down inside a PolicyQuestion argument card (#5938):
// shows sitting officials who raised this argument across jurisdictions, redacted excerpts,
// and other policy questions sharing the same Boydstun frame and stance.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchArgumentLeaders, type ArgumentLeaders } from '../../api/policyQuestions'
import { expandStateName, titleCaseCity } from '../../utils/formatters'

export function ArgumentLeadersView({ data }: { data: ArgumentLeaders }) {
  return (
    <div className="mt-3 space-y-3 border-t border-gray-200 pt-3" data-testid="argument-leaders-panel">
      <div>
        <h3 className="text-xs font-semibold text-gray-700">
          Officials on record ({data.leaders.length})
        </h3>
        {data.leaders.length === 0 ? (
          <p className="mt-1 text-xs text-gray-600">
            No sitting official attribution on record yet for the meetings we have read.
          </p>
        ) : (
          <ul className="mt-2 space-y-2">
            {data.leaders.map((leader, idx) => {
              const place = [
                leader.jurisdiction_name ? titleCaseCity(leader.jurisdiction_name) : null,
                leader.state_code ? expandStateName(leader.state_code) : null,
              ]
                .filter(Boolean)
                .join(', ')
              return (
                <li
                  key={`${leader.source_id}-${leader.person_id ?? leader.name ?? idx}`}
                  className="rounded-md bg-gray-50 p-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="font-semibold text-gray-900">
                      {leader.person_id && leader.name ? (
                        <Link
                          to={`/person/${encodeURIComponent(leader.person_id)}`}
                          className="text-teal-800 underline underline-offset-2 hover:text-teal-950"
                        >
                          {leader.name}
                        </Link>
                      ) : (
                        leader.name || leader.role
                      )}
                      <span className="ml-1.5 font-normal text-gray-700">
                        {leader.name ? leader.role : ''}
                        {leader.heard ? ' (as heard)' : ''}
                      </span>
                    </span>
                    <span className="text-gray-600">{place}</span>
                  </div>
                  {leader.verbatim_excerpt && (
                    <p className="mt-1 text-gray-800">
                      <span className="font-semibold text-gray-700">Recorded point: </span>
                      {leader.verbatim_excerpt}
                    </p>
                  )}
                  <div className="mt-1 flex flex-wrap gap-2 text-gray-600">
                    <Link
                      to={`/decisions/${encodeURIComponent(leader.source_id)}`}
                      className="text-teal-800 hover:underline"
                    >
                      {leader.headline || 'View decision'}
                    </Link>
                    {leader.outcome_family && <span>· {leader.outcome_family}</span>}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>

      {data.similar_arguments.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold text-gray-700">
            Similar reasons on other questions
          </h3>
          <ul className="mt-1.5 space-y-1.5">
            {data.similar_arguments.map((sa) => (
              <li key={sa.argument_id} className="text-xs text-gray-700">
                <Link
                  to={`/policy-question/${encodeURIComponent(sa.question_id)}`}
                  className="font-semibold text-teal-800 hover:underline"
                >
                  {sa.label}
                </Link>
                {sa.question_text && (
                  <span className="ml-1 text-gray-600">— {sa.question_text}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export default function ArgumentLeadersPanel({
  questionId,
  argumentId,
}: {
  questionId: string
  argumentId: string
}) {
  const { data, isLoading, isError } = useQuery<ArgumentLeaders>({
    queryKey: ['policy-question-argument-leaders', questionId, argumentId],
    queryFn: () => fetchArgumentLeaders(questionId, argumentId),
    staleTime: 10 * 60_000,
  })
  if (isLoading) {
    return (
      <p className="mt-3 border-t border-gray-200 pt-3 text-xs text-gray-600">
        Loading officials and related arguments…
      </p>
    )
  }
  if (isError || !data) {
    return (
      <p className="mt-3 border-t border-gray-200 pt-3 text-xs text-red-700">
        Could not load officials for this argument right now.
      </p>
    )
  }
  return <ArgumentLeadersView data={data} />
}
