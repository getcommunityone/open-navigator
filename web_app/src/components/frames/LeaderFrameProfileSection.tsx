// Aggregate Leader Frame Profile on /person/:id for sitting officials (#5938).
// Shows which Boydstun everyday frames and policy questions the official has raised on record,
// plus officials in other jurisdictions who raised the same arguments. Renders nothing when empty.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchLeaderFrameProfile, type LeaderFrameProfile } from '../../api/policyQuestions'
import { expandStateName, titleCaseCity } from '../../utils/formatters'
import NeutralLineNote from '../NeutralLineNote'

export function LeaderFrameProfileView({ profile }: { profile: LeaderFrameProfile }) {
  if (!profile.arguments.length) return null
  return (
    <section
      aria-labelledby="leader-frame-profile-heading"
      className="mt-6 rounded-lg bg-white p-6 shadow-sm"
      data-testid="leader-frame-profile"
    >
      <h2 id="leader-frame-profile-heading" className="text-lg font-bold text-gray-900">
        Arguments &amp; frames on the record
      </h2>
      <NeutralLineNote className="mt-1 text-xs text-gray-600" />

      {profile.frame_totals.length > 0 && (
        <ul className="mt-4 flex flex-wrap gap-2">
          {profile.frame_totals.map((f) => (
            <li
              key={f.frame_id}
              className="rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-900"
            >
              {f.everyday_frame}
              <span className="ml-1.5 font-normal text-teal-900">
                For: {f.pro_count} · Against: {f.con_count}
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-5 space-y-3">
        {profile.arguments.map((a, idx) => (
          <div
            key={`${a.argument_id}-${idx}`}
            className="rounded-md border border-gray-200 p-3 text-sm"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded px-2 py-0.5 text-xs font-bold ${
                  a.stance === 'pro'
                    ? 'bg-green-100 text-green-900'
                    : a.stance === 'con'
                    ? 'bg-red-100 text-red-900'
                    : 'bg-gray-100 text-gray-800'
                }`}
              >
                {a.stance === 'pro' ? 'For' : a.stance === 'con' ? 'Against' : 'Raised'}
              </span>
              <Link
                to={`/policy-question/${encodeURIComponent(a.question_id)}`}
                className="font-semibold text-gray-900 hover:text-teal-800 hover:underline"
              >
                {a.label}
              </Link>
              {a.everyday_frame && (
                <span className="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-700">
                  {a.everyday_frame}
                </span>
              )}
            </div>
            {a.question_text && <p className="mt-1 text-xs text-gray-600">{a.question_text}</p>}
            {a.verbatim_excerpt && (
              <p className="mt-1.5 text-sm text-gray-800">
                <span className="font-semibold text-gray-700">Recorded point: </span>
                {a.verbatim_excerpt}
              </p>
            )}
          </div>
        ))}
      </div>

      {profile.similar_leaders.length > 0 && (
        <div className="mt-6 border-t border-gray-200 pt-4">
          <h3 className="text-sm font-bold text-gray-900">
            Officials in other places who raised this same point
          </h3>
          <ul className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {profile.similar_leaders.map((peer, idx) => {
              const place = [
                peer.jurisdiction_name ? titleCaseCity(peer.jurisdiction_name) : null,
                peer.state_code ? expandStateName(peer.state_code) : null,
              ]
                .filter(Boolean)
                .join(', ')
              return (
                <li
                  key={`${peer.argument_id}-${peer.person_id ?? peer.name}-${idx}`}
                  className="rounded-md border border-gray-200 bg-gray-50 p-3 text-xs"
                >
                  <div className="font-semibold text-gray-900">
                    {peer.person_id ? (
                      <Link
                        to={`/person/${encodeURIComponent(peer.person_id)}`}
                        className="text-teal-800 underline underline-offset-2 hover:text-teal-950"
                      >
                        {peer.name}
                      </Link>
                    ) : (
                      peer.name
                    )}
                    <span className="ml-1.5 font-normal text-gray-700">{peer.role}</span>
                  </div>
                  <div className="text-gray-600">{place}</div>
                  {peer.argument_label && (
                    <Link
                      to={`/policy-question/${encodeURIComponent(peer.question_id)}`}
                      className="mt-1 block font-medium text-teal-800 hover:underline"
                    >
                      {peer.argument_label}
                    </Link>
                  )}
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </section>
  )
}

export default function LeaderFrameProfileSection({ personId }: { personId: string }) {
  const { data } = useQuery<LeaderFrameProfile>({
    queryKey: ['leader-frame-profile', personId],
    queryFn: () => fetchLeaderFrameProfile(personId),
    staleTime: 10 * 60_000,
    retry: 0,
  })
  if (!data || !data.arguments.length) return null
  return <LeaderFrameProfileView profile={data} />
}
