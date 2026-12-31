// Aggregate Pro vs Con breakdown by everyday Boydstun policy frame (#5938).
import type { QuestionFrameProfile } from '../../api/policyQuestions'
import ChartFrame from '../chart/ChartFrame'
import NeutralLineNote from '../NeutralLineNote'

const BAR_COLORS = {
  pro: '#15803d',
  con: '#b91c1c',
} as const

export default function QuestionFrameProfileView({ profile }: { profile: QuestionFrameProfile }) {
  if (!profile.frames.length) return null
  return (
    <section
      aria-labelledby="question-frame-profile-heading"
      className="rounded-lg border border-gray-200 bg-white p-5"
      data-testid="question-frame-profile"
    >
      <ChartFrame
        title={
          <span id="question-frame-profile-heading">
            Arguments by frame ({profile.total_arguments} recurring point
            {profile.total_arguments === 1 ? '' : 's'}
            {profile.total_places > 0
              ? ` across ${profile.total_places} place${profile.total_places === 1 ? '' : 's'}`
              : ''}
            )
          </span>
        }
        titleAs="h2"
        legend={[
          { key: 'pro', label: 'Snippets for', color: BAR_COLORS.pro },
          { key: 'con', label: 'Snippets against', color: BAR_COLORS.con },
        ]}
        titleSupport="Counts sum canonical_argument.member_count (clustered argument snippets from competing_views), not unique places or officials."
        source={<NeutralLineNote className="mt-1 text-xs text-gray-600" />}
      >
        <ul className="space-y-3">
          {profile.frames.map((f) => {
            const total = f.pro_members + f.con_members
            const proPct = total > 0 ? Math.round((f.pro_members / total) * 100) : 0
            const conPct = total > 0 ? 100 - proPct : 0
            return (
              <li key={f.frame_id} className="space-y-1">
                <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                  <span className="font-semibold text-gray-900">
                    {f.everyday_frame}
                    {f.frame_label && f.frame_label !== f.everyday_frame && (
                      <span className="ml-1.5 text-xs font-normal text-gray-600">
                        ({f.frame_label})
                      </span>
                    )}
                  </span>
                  <span className="text-xs text-gray-700">
                    <span className="font-semibold text-green-800">
                      For: {f.pro_members} snippets
                    </span>
                    {' · '}
                    <span className="font-semibold text-red-800">
                      Against: {f.con_members} snippets
                    </span>
                    {f.places_count > 0 && (
                      <span className="text-gray-600">
                        {' '}
                        · {f.places_count} place{f.places_count === 1 ? '' : 's'}
                      </span>
                    )}
                  </span>
                </div>
                {total > 0 && (
                  <div
                    className="flex h-2 w-full overflow-hidden rounded-full bg-gray-100"
                    role="img"
                    aria-label={`${f.everyday_frame}: ${f.pro_members} snippets for, ${f.con_members} snippets against`}
                  >
                    {proPct > 0 && (
                      <div style={{ width: `${proPct}%`, backgroundColor: BAR_COLORS.pro }} />
                    )}
                    {conPct > 0 && (
                      <div style={{ width: `${conPct}%`, backgroundColor: BAR_COLORS.con }} />
                    )}
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      </ChartFrame>
    </section>
  )
}
